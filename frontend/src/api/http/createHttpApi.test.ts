import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { useMockApi } from '../../../test/msw'
import { ApiError } from '../ReviewApi'
import type { Account } from '../types'
import { createHttpApi } from './createHttpApi'

const server = useMockApi()

const ACCOUNT: Account = {
  id: 7,
  username: 'kiemthu',
  full_name: 'Lê Thị Kiểm Thử',
  title: 'Phó đội trưởng',
  unit: 'Đội kiểm thử',
  role: 'officer',
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise
  } catch (error) {
    if (error instanceof ApiError) return error
    throw error
  }
  throw new Error('expected the call to fail')
}

describe('the HTTP API, /api/auth', () => {
  it('logs in with the username and password as JSON', async () => {
    let sent: unknown = null
    server.use(
      http.post('/api/auth/login', async ({ request }) => {
        sent = await request.json()
        return HttpResponse.json(ACCOUNT)
      }),
    )
    expect(await createHttpApi().login('kiemthu', 'mat-khau')).toEqual(ACCOUNT)
    expect(sent).toEqual({ username: 'kiemthu', password: 'mat-khau' })
  })

  it('turns a refused login into an ApiError with its status and detail', async () => {
    server.use(http.post('/api/auth/login', () => HttpResponse.json({ detail: 'Wrong username or password' }, { status: 401 })))
    const error = await failure(createHttpApi().login('kiemthu', 'sai'))
    expect(error.status).toBe(401)
    expect(error.message).toBe('Wrong username or password')
  })

  it('asks for the account of the session', async () => {
    server.use(http.get('/api/auth/me', () => HttpResponse.json(ACCOUNT)))
    expect(await createHttpApi().me()).toEqual(ACCOUNT)
  })

  it('logs out', async () => {
    let called = false
    server.use(
      http.post('/api/auth/logout', () => {
        called = true
        return new HttpResponse(null, { status: 204 })
      }),
    )
    await expect(createHttpApi().logout()).resolves.toBeUndefined()
    expect(called).toBe(true)
  })

  it('reports an answer that is not JSON by its status', async () => {
    server.use(http.get('/api/auth/me', () => new HttpResponse('Bad Gateway', { status: 502 })))
    expect((await failure(createHttpApi().me())).status).toBe(502)
  })
})

const SEGMENT = {
  id: 41,
  camera_id: 'cam-a',
  camera_name: 'Camera A',
  recorded_at: '2026-11-19T07:00:00Z',
  original_filename: 'cam-a.mp4',
  size_bytes: 1024,
  submitted_via: 'device' as const,
  submitted_by: null,
  state: 'processing' as const,
  stage: 'tracking',
  progress: 0.5,
  failure: null,
  case_count: 0,
  created_at: '2026-11-19T07:05:00Z',
  finished_at: null,
}

describe('the HTTP API, cameras and segments (Part 7)', () => {
  it('asks for the cameras', async () => {
    const camera = {
      camera_id: 'cam-a', name: 'Camera A', location: 'Ngã tư A', active: true,
      in_detection: true, rules: ['red_light'], motion: 'fixed', frame_size: [1280, 720],
    }
    server.use(http.get('/api/cameras', () => HttpResponse.json([camera])))
    expect(await createHttpApi().cameras()).toEqual([camera])
  })

  it('asks for a page of segments with its filters', async () => {
    let query = ''
    server.use(
      http.get('/api/segments', ({ request }) => {
        query = new URL(request.url).search
        return HttpResponse.json({ items: [SEGMENT], total: 1, page: 2, page_size: 10 })
      }),
    )
    const page = await createHttpApi().segments({ state: 'processing', page: 2, page_size: 10 })
    expect(page.items).toEqual([SEGMENT])
    expect(new URLSearchParams(query)).toEqual(new URLSearchParams('state=processing&page=2&page_size=10'))
  })

  it('asks for one segment and names its video', async () => {
    server.use(http.get('/api/segments/41', () => HttpResponse.json({ ...SEGMENT, cases: [] })))
    const api = createHttpApi()
    expect((await api.segment(41)).cases).toEqual([])
    expect(api.segmentVideoUrl(41)).toBe('/api/segments/41/video')
  })

  it('uploads a segment as a form and reports the upload done', async () => {
    let sent = ''
    server.use(
      http.post('/api/segments', async ({ request }) => {
        // Read as text: jsdom's File is not Node's, so the file part reaches the mock without its name and bytes, and
        // request.formData() cannot parse it. The upload of a real file is checked against the API in a browser.
        sent = await request.text()
        return HttpResponse.json({ ...SEGMENT, state: 'received' }, { status: 202 })
      }),
    )
    const progress: number[] = []
    const video = new File(['clip'], 'cam-a.mp4', { type: 'video/mp4' })
    const segment = await createHttpApi().uploadSegment(
      { video, camera_id: 'cam-a', recorded_at: '2026-11-19T14:00:00+07:00' },
      (fraction) => progress.push(fraction),
    )
    expect(segment.state).toBe('received')
    for (const part of ['name="video"', 'name="camera_id"', 'cam-a', 'name="recorded_at"', '2026-11-19T14:00:00+07:00']) {
      expect(sent).toContain(part)
    }
    expect(progress.at(-1)).toBe(1)
  })

  it('turns a refused upload into an ApiError with its status', async () => {
    server.use(http.post('/api/segments', () => HttpResponse.json({ detail: 'The upload is larger than 4096 MB' }, { status: 413 })))
    const video = new File(['clip'], 'cam-a.mp4', { type: 'video/mp4' })
    const error = await failure(createHttpApi().uploadSegment({ video, camera_id: 'cam-a', recorded_at: '2026-11-19T14:00:00+07:00' }))
    expect(error.status).toBe(413)
  })
})

// The answers below are only passed through by the client, so each is the smallest object that tells them apart.
describe('the HTTP API, cases, the register and decisions (Part 8)', () => {
  it('asks for a page of cases with its filters', async () => {
    let query = ''
    server.use(
      http.get('/api/cases', ({ request }) => {
        query = new URL(request.url).search
        return HttpResponse.json({ items: [], total: 0, page: 1, page_size: 20 })
      }),
    )
    const page = await createHttpApi().cases({
      status: 'pending', violation_type: 'red_light', camera_id: 'cam-a', date_from: '2026-11-18', date_to: '2026-11-19', q: '51H',
    })
    expect(page.total).toBe(0)
    expect(new URLSearchParams(query)).toEqual(
      new URLSearchParams('status=pending&violation_type=red_light&camera_id=cam-a&date_from=2026-11-18&date_to=2026-11-19&q=51H'),
    )
  })

  it('asks for one case, its history and its owner', async () => {
    server.use(
      http.get('/api/cases/5', () => HttpResponse.json({ id: 5, status: 'approved' })),
      http.get('/api/cases/5/events', () => HttpResponse.json([{ id: 1, kind: 'approved' }])),
      http.get('/api/cases/5/owner', () => HttpResponse.json({ found: true, warnings: [] })),
    )
    const api = createHttpApi()
    expect(await api.getCase(5)).toEqual({ id: 5, status: 'approved' })
    expect(await api.caseEvents(5)).toEqual([{ id: 1, kind: 'approved' }])
    expect(await api.owner(5)).toEqual({ found: true, warnings: [] })
  })

  it('approves, rejects and corrects a plate, each with its method and body', async () => {
    const sent: [string, string, unknown][] = []
    const record = async ({ request }: { request: Request }) => {
      sent.push([request.method, new URL(request.url).pathname, await request.json()])
      return HttpResponse.json({ id: 5 })
    }
    server.use(
      http.post('/api/cases/5/approve', record),
      http.post('/api/cases/5/reject', record),
      http.put('/api/cases/5/plate', record),
    )
    const api = createHttpApi()
    await api.approve(5, { plate: '51H67890', notes: null })
    await api.reject(5, { reason: 'Xe dừng đúng vạch' })
    await api.correctPlate(5, { plate: '51H67891' })
    expect(sent).toEqual([
      ['POST', '/api/cases/5/approve', { plate: '51H67890', notes: null }],
      ['POST', '/api/cases/5/reject', { reason: 'Xe dừng đúng vạch' }],
      ['PUT', '/api/cases/5/plate', { plate: '51H67891' }],
    ])
  })

  it('turns an act on a case another authority has reviewed into an ApiError 409', async () => {
    server.use(http.post('/api/cases/5/approve', () => HttpResponse.json({ detail: 'Case 5 is approved' }, { status: 409 })))
    const error = await failure(createHttpApi().approve(5, { plate: '51H67890', notes: null }))
    expect([error.status, error.message]).toEqual([409, 'Case 5 is approved'])
  })

  it('asks for the fine rules', async () => {
    server.use(http.get('/api/fine-rules', () => HttpResponse.json([{ id: 1, violation_type: 'red_light' }])))
    expect(await createHttpApi().fineRules()).toEqual([{ id: 1, violation_type: 'red_light' }])
  })

  it('issues a decision with its amount', async () => {
    let sent: unknown = null
    server.use(
      http.post('/api/cases/5/decision', async ({ request }) => {
        sent = await request.json()
        return HttpResponse.json({ id: 3, number: '1/QĐ-XPHC' }, { status: 201 })
      }),
    )
    expect(await createHttpApi().issueDecision(5, { amount: 19_000_000 })).toEqual({ id: 3, number: '1/QĐ-XPHC' })
    expect(sent).toEqual({ amount: 19_000_000 })
  })

  it('asks for a page of decisions and for one decision', async () => {
    let query = ''
    server.use(
      http.get('/api/decisions', ({ request }) => {
        query = new URL(request.url).search
        return HttpResponse.json({ items: [], total: 0, page: 2, page_size: 10 })
      }),
      http.get('/api/decisions/3', () => HttpResponse.json({ id: 3, number: '1/QĐ-XPHC' })),
    )
    const api = createHttpApi()
    expect((await api.decisions({ page: 2, page_size: 10 })).page).toBe(2)
    expect(new URLSearchParams(query)).toEqual(new URLSearchParams('page=2&page_size=10'))
    expect(await api.decision(3)).toEqual({ id: 3, number: '1/QĐ-XPHC' })
  })

  it("asks for the dashboard's figures", async () => {
    server.use(http.get('/api/stats', () => HttpResponse.json({ segments_in_progress: 2, decisions: null })))
    expect(await createHttpApi().stats()).toEqual({ segments_in_progress: 2, decisions: null })
  })
})
