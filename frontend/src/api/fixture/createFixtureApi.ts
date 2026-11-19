// An in-memory ReviewApi for the static interface and the tests. It keeps the contract's rules that the
// interface depends on (roles, states, 409 and 422), not the API's internals.
import { normalizePlate, plateError } from '../../lib/plates'
import { vietnamDay } from '../../lib/format'
import { ApiError } from '../ReviewApi'
import type { CaseFilters, PageParams, ReviewApi, SegmentFilters, SegmentUpload } from '../ReviewApi'
import type { Account, Case, CaseSummary, Segment, SegmentState, Stats } from '../types'
import { buildDecision, CLIP_URL, DEMO_PASSWORD, fineRuleFor, seed } from './data'
import type { Store } from './data'

export interface FixtureOptions {
  now?: () => Date
  /** Delay of every answer, to show loading states; 0 in tests. */
  latencyMs?: number
  /** Start logged in as this account. */
  user?: string
  /** Where the logged-in username is kept, so a reload keeps the session. In memory by default. */
  session?: { get(): string | null; set(username: string | null): void }
}

const IN_PROGRESS: SegmentState[] = ['received', 'queued', 'processing', 'importing']

function page<T>(items: T[], params: PageParams = {}) {
  const pageNumber = params.page ?? 1
  const size = params.page_size ?? 20
  return { items: items.slice((pageNumber - 1) * size, pageNumber * size), total: items.length, page: pageNumber, page_size: size }
}

function summary(c: Case): CaseSummary {
  const { id, segment_id, camera_id, camera_name, violation_type, vehicle_class, trigger_at, status, plate, ocr_status, ocr_text, needs_attention, thumbnail_url } = c
  return { id, segment_id, camera_id, camera_name, violation_type, vehicle_class, trigger_at, status, plate, ocr_status, ocr_text, needs_attention, thumbnail_url }
}

function memorySession(initial: string | null) {
  let username = initial
  return { get: () => username, set: (value: string | null) => { username = value } }
}

export function createFixtureApi(options: FixtureOptions = {}): ReviewApi {
  const now = options.now ?? (() => new Date())
  const latency = options.latencyMs ?? 250
  const session = options.session ?? memorySession(options.user ?? null)
  if (options.user) session.set(options.user)
  const store: Store = seed(now())
  // Segments uploaded in this session move through the states with time, as the worker would move them.
  const uploadedAt = new Map<number, number>()

  function answer<T>(value: T): Promise<T> {
    const copy = structuredClone(value)
    return new Promise((resolve) => setTimeout(() => resolve(copy), latency))
  }

  function fail(status: number, detail: string): Promise<never> {
    return new Promise((_, reject) => setTimeout(() => reject(new ApiError(status, detail)), latency))
  }

  function currentUser(): Account | null {
    const username = session.get()
    return store.accounts.find((a) => a.username === username) ?? null
  }

  // Runs `body` for a logged-in account, with the role when one is given; otherwise answers 401 or 403.
  function guarded<T>(role: Account['role'] | null, body: (user: Account) => T | Promise<T>): Promise<T> {
    const user = currentUser()
    if (!user) return fail(401, 'Not logged in')
    if (role && user.role !== role) return fail(403, 'Not allowed for this role')
    try {
      const result = body(user)
      return result instanceof Promise ? result : answer(result)
    } catch (error) {
      if (error instanceof ApiError) return fail(error.status, error.message)
      throw error
    }
  }

  function advance(segment: Segment): Segment {
    const start = uploadedAt.get(segment.id)
    if (start === undefined) return segment
    const elapsed = (now().getTime() - start) / 1000
    if (elapsed < 3) return { ...segment, state: 'received' }
    if (elapsed < 6) return { ...segment, state: 'queued' }
    if (elapsed < 21) {
      const progress = (elapsed - 6) / 15
      const stage = progress < 0.7 ? 'tracking' : progress < 0.9 ? 'rules' : 'evidence'
      return { ...segment, state: 'processing', stage, progress }
    }
    if (elapsed < 24) return { ...segment, state: 'importing', stage: null, progress: null }
    return { ...segment, state: 'done', finished_at: new Date(start + 24_000).toISOString() }
  }

  function findCase(id: number, user: Account): Case {
    const c = store.cases.find((x) => x.id === id)
    if (!c) throw new ApiError(404, 'No such case')
    return user.role === 'authority' ? c : { ...c, decision: null }
  }

  function storedCase(id: number): Case {
    const c = store.cases.find((x) => x.id === id)
    if (!c) throw new ApiError(404, 'No such case')
    return c
  }

  function checkedPlate(text: string): string {
    const error = plateError(text)
    if (error) throw new ApiError(422, 'The plate needs 5 to 12 letters or digits')
    return normalizePlate(text)
  }

  function logEvent(c: Case, user: Account, kind: Store['events'][number]['kind'], data: Record<string, unknown>) {
    store.events.push({ id: store.events.length + 1, case_id: c.id, kind, actor: { id: user.id, full_name: user.full_name }, data, at: now().toISOString() })
  }

  function lookup(c: Case) {
    if (c.status !== 'approved' && c.status !== 'decided') throw new ApiError(409, 'The case is not approved')
    const entry = store.register.find((r) => r.vehicle.plate === c.plate)
    if (!entry) return { plate: c.plate!, found: false, owner: null, vehicle: null, fine_rule: null, warnings: [] as ('vehicle_type_mismatch' | 'no_fine_rule')[] }
    const rule = fineRuleFor(store, c.violation_type, entry.vehicle.vehicle_type)
    const warnings: ('vehicle_type_mismatch' | 'no_fine_rule')[] = []
    if (entry.vehicle.vehicle_type !== c.vehicle_class) warnings.push('vehicle_type_mismatch')
    if (!rule) warnings.push('no_fine_rule')
    return { plate: c.plate!, found: true, owner: entry.owner, vehicle: entry.vehicle, fine_rule: rule, warnings }
  }

  return {
    login(username, password) {
      const account = store.accounts.find((a) => a.username === username)
      if (!account || password !== DEMO_PASSWORD) return fail(401, 'Wrong username or password')
      session.set(account.username)
      return answer(account)
    },

    logout() {
      session.set(null)
      return answer(undefined)
    },

    me() {
      return guarded(null, (user) => user)
    },

    cameras() {
      return guarded(null, () => store.cameras)
    },

    segments(filters: SegmentFilters = {}) {
      return guarded(null, () => {
        const items = store.segments
          .map(advance)
          .filter((s) => !filters.camera_id || s.camera_id === filters.camera_id)
          .filter((s) => !filters.state || s.state === filters.state)
          .sort((a, b) => b.created_at.localeCompare(a.created_at))
        return page(items, filters)
      })
    },

    segment(id) {
      return guarded(null, () => {
        const found = store.segments.find((s) => s.id === id)
        if (!found) throw new ApiError(404, 'No such segment')
        const cases = store.cases.filter((c) => c.segment_id === id).map(summary)
        return { ...advance(found), cases }
      })
    },

    segmentVideoUrl() {
      return CLIP_URL
    },

    uploadSegment(upload: SegmentUpload, onProgress) {
      return guarded('authority', async (user) => {
        const camera = store.cameras.find((c) => c.camera_id === upload.camera_id)
        if (!camera || !camera.in_detection) throw new ApiError(422, 'Unknown camera, or not in the detection service')
        for (const fraction of [0.25, 0.5, 0.75, 1]) {
          await new Promise((resolve) => setTimeout(resolve, latency))
          onProgress?.(fraction)
        }
        const id = Math.max(...store.segments.map((s) => s.id)) + 1
        const created: Segment = {
          id,
          camera_id: camera.camera_id,
          camera_name: camera.name,
          recorded_at: upload.recorded_at,
          original_filename: upload.video.name,
          size_bytes: upload.video.size,
          submitted_via: 'web',
          submitted_by: { id: user.id, full_name: user.full_name },
          state: 'received',
          stage: null,
          progress: null,
          failure: null,
          case_count: 0,
          created_at: now().toISOString(),
          finished_at: null,
        }
        store.segments.push(created)
        uploadedAt.set(id, now().getTime())
        return structuredClone(created)
      })
    },

    cases(filters: CaseFilters = {}) {
      return guarded(null, () => {
        const q = filters.q ? normalizePlate(filters.q) : ''
        const items = store.cases
          .filter((c) => !filters.status || c.status === filters.status)
          .filter((c) => !filters.violation_type || c.violation_type === filters.violation_type)
          .filter((c) => !filters.camera_id || c.camera_id === filters.camera_id)
          .filter((c) => !filters.date_from || vietnamDay(c.trigger_at) >= filters.date_from)
          .filter((c) => !filters.date_to || vietnamDay(c.trigger_at) <= filters.date_to)
          .filter((c) => !q || (c.plate ?? '').includes(q) || (c.ocr_text ?? '').includes(q))
          .sort((a, b) => b.trigger_at.localeCompare(a.trigger_at))
          .map(summary)
        return page(items, filters)
      })
    },

    getCase(id) {
      return guarded(null, (user) => findCase(id, user))
    },

    approve(id, body) {
      return guarded('authority', (user) => {
        const c = storedCase(id)
        if (c.status !== 'pending') throw new ApiError(409, 'The case is not pending')
        const plate = checkedPlate(body.plate)
        c.status = 'approved'
        c.plate = plate
        c.plate_source = c.ocr_status === 'read' && c.ocr_text === plate ? 'ocr' : 'reviewer'
        c.notes = body.notes ?? null
        c.reviewer = { id: user.id, full_name: user.full_name }
        c.reviewed_at = now().toISOString()
        logEvent(c, user, 'approved', { plate, plate_source: c.plate_source, notes: c.notes })
        return c
      })
    },

    reject(id, body) {
      return guarded('authority', (user) => {
        const c = storedCase(id)
        if (c.status !== 'pending' && c.status !== 'approved') throw new ApiError(409, 'The case cannot be rejected now')
        if (!body.reason.trim()) throw new ApiError(422, 'A reason is needed')
        const from = c.status
        c.status = 'rejected'
        c.reject_reason = body.reason.trim()
        c.reviewer = { id: user.id, full_name: user.full_name }
        c.reviewed_at = now().toISOString()
        c.evidence = { deleted: true, clip_url: null, frames: [], plate_url: null }
        c.thumbnail_url = null
        logEvent(c, user, 'rejected', { reason: c.reject_reason, from_status: from })
        return c
      })
    },

    correctPlate(id, body) {
      return guarded('authority', (user) => {
        const c = storedCase(id)
        if (c.status !== 'approved') throw new ApiError(409, 'The case is not approved')
        const plate = checkedPlate(body.plate)
        logEvent(c, user, 'plate_changed', { before: c.plate, after: plate })
        c.plate = plate
        c.plate_source = c.ocr_status === 'read' && c.ocr_text === plate ? 'ocr' : 'reviewer'
        return c
      })
    },

    owner(id) {
      return guarded('authority', () => lookup(storedCase(id)))
    },

    caseEvents(id) {
      return guarded(null, (user) => {
        storedCase(id)
        // As the API: an officer learns that a decision was issued, never its number or amount.
        const hidden = (kind: string) => user.role !== 'authority' && kind === 'decision_issued'
        return store.events
          .filter((e) => e.case_id === id)
          .map(({ case_id: _, ...event }) => (hidden(event.kind) ? { ...event, data: {} } : event))
      })
    },

    fineRules() {
      return guarded('authority', () => store.fineRules)
    },

    issueDecision(caseId, body) {
      return guarded('authority', (user) => {
        const c = storedCase(caseId)
        if (c.status !== 'approved') throw new ApiError(409, 'The case is not approved')
        const found = lookup(c)
        if (!found.found || !found.fine_rule) throw new ApiError(409, 'No owner or no fine rule for this case')
        const rule = found.fine_rule
        if (body.amount < rule.min_amount || body.amount > rule.max_amount) throw new ApiError(422, 'The amount is outside the legal range')
        const decision = buildDecision(store, c, user, body.amount, now().toISOString())
        store.decisions.push(decision)
        c.status = 'decided'
        c.decision = { id: decision.id, number: decision.number }
        logEvent(c, user, 'decision_issued', { decision_id: decision.id, number: decision.number, amount: body.amount })
        const { case_id: _, ...shown } = decision
        return shown
      })
    },

    decisions(params: PageParams = {}) {
      return guarded('authority', () => {
        const items = [...store.decisions]
          .sort((a, b) => b.issued_at.localeCompare(a.issued_at))
          .map((d) => ({
            id: d.id,
            number: d.number,
            issued_at: d.issued_at,
            case_id: d.case_id,
            owner_name: d.owner.full_name,
            plate: d.vehicle.plate,
            violation_type: d.violation.violation_type,
            amount: d.amount,
          }))
        return page(items, params)
      })
    },

    decision(id) {
      return guarded('authority', () => {
        const found = store.decisions.find((d) => d.id === id)
        if (!found) throw new ApiError(404, 'No such decision')
        const { case_id: _, ...shown } = found
        return shown
      })
    },

    stats() {
      return guarded(null, (user) => {
        const byStatus = { pending: 0, approved: 0, rejected: 0, decided: 0 }
        const byType = { red_light: 0, wrong_way: 0 }
        const byCamera = new Map<string, { camera_id: string; camera_name: string; count: number }>()
        const byDay = new Map<string, number>()
        for (const c of store.cases) {
          byStatus[c.status] += 1
          byType[c.violation_type] += 1
          const entry = byCamera.get(c.camera_id) ?? { camera_id: c.camera_id, camera_name: c.camera_name, count: 0 }
          entry.count += 1
          byCamera.set(c.camera_id, entry)
          byDay.set(vietnamDay(c.trigger_at), (byDay.get(vietnamDay(c.trigger_at)) ?? 0) + 1)
        }
        const days = Array.from({ length: 14 }, (_, i) => {
          const date = vietnamDay(new Date(now().getTime() - (13 - i) * 86_400_000).toISOString())
          return { date, count: byDay.get(date) ?? 0 }
        })
        const stats: Stats = {
          cases_by_status: byStatus,
          cases_by_type: byType,
          cases_by_camera: [...byCamera.values()].sort((a, b) => b.count - a.count),
          cases_per_day: days,
          segments_in_progress: store.segments.map(advance).filter((s) => IN_PROGRESS.includes(s.state)).length,
          decisions:
            user.role === 'authority'
              ? { count: store.decisions.length, total_amount: store.decisions.reduce((sum, d) => sum + d.amount, 0) }
              : null,
        }
        return stats
      })
    },
  }
}

