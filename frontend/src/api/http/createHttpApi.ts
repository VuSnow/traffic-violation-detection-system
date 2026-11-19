// The review API over HTTP (design, Section 12). The browser talks to one origin only (nginx, or Vite's proxy in
// development), so the session cookie travels with every request.
import { ApiError } from '../ReviewApi'
import type { ReviewApi, SegmentUpload } from '../ReviewApi'
import type { paths } from '../schema'
import type {
  Account,
  Camera,
  Case,
  CaseEvent,
  CasePage,
  Decision,
  DecisionPage,
  FineRule,
  OwnerLookup,
  Segment,
  SegmentDetail,
  SegmentPage,
  Stats,
} from '../types'

type Method = 'GET' | 'POST' | 'PUT'
type Query = Record<string, string | number | undefined>

/** A path of the contract (only those compile), its parameters filled in, and its query. */
export function route(template: keyof paths, params: Record<string, string | number> = {}, query: Query = {}): string {
  const path = template.replace(/\{(\w+)\}/g, (_, name: string) => encodeURIComponent(String(params[name])))
  const search = new URLSearchParams()
  for (const [name, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') search.set(name, String(value))
  }
  const text = search.toString()
  return text ? `${path}?${text}` : path
}

/** The API's `detail` if the answer has one, else the status text. */
function detailOf(text: string, fallback: string): string {
  try {
    const data = JSON.parse(text) as { detail?: unknown }
    if (typeof data.detail === 'string') return data.detail
  } catch {
    // not JSON
  }
  return fallback
}

export function createHttpApi(origin: string = window.location.origin): ReviewApi {
  async function request<T>(method: Method, url: string, body?: unknown): Promise<T> {
    const response = await fetch(new URL(url, origin), {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    if (!response.ok) {
      throw new ApiError(response.status, detailOf(await response.text(), response.statusText || `HTTP ${response.status}`))
    }
    if (response.status === 204) return undefined as T
    return (await response.json()) as T
  }

  // fetch cannot report how much of an upload is sent; XMLHttpRequest can, for the simulator's progress bar.
  function upload(url: string, form: FormData, onProgress?: (fraction: number) => void): Promise<Segment> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      xhr.open('POST', String(new URL(url, origin)))
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) onProgress?.(event.loaded / event.total)
      }
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          onProgress?.(1)
          resolve(JSON.parse(xhr.responseText) as Segment)
        } else {
          reject(new ApiError(xhr.status, detailOf(xhr.responseText, xhr.statusText || `HTTP ${xhr.status}`)))
        }
      }
      xhr.onerror = () => reject(new TypeError('The upload did not reach the server'))
      xhr.send(form)
    })
  }

  return {
    login: (username, password) => request<Account>('POST', route('/api/auth/login'), { username, password }),
    logout: () => request<void>('POST', route('/api/auth/logout')),
    me: () => request<Account>('GET', route('/api/auth/me')),
    cameras: () => request<Camera[]>('GET', route('/api/cameras')),
    segments: (filters = {}) => request<SegmentPage>('GET', route('/api/segments', {}, { ...filters })),
    segment: (id) => request<SegmentDetail>('GET', route('/api/segments/{segment_id}', { segment_id: id })),
    segmentVideoUrl: (id) => route('/api/segments/{segment_id}/video', { segment_id: id }),
    uploadSegment: (segmentUpload: SegmentUpload, onProgress) => {
      const form = new FormData()
      form.append('video', segmentUpload.video)
      form.append('camera_id', segmentUpload.camera_id)
      form.append('recorded_at', segmentUpload.recorded_at)
      return upload(route('/api/segments'), form, onProgress)
    },
    cases: (filters = {}) => request<CasePage>('GET', route('/api/cases', {}, { ...filters })),
    getCase: (id) => request<Case>('GET', route('/api/cases/{case_id}', { case_id: id })),
    approve: (id, body) => request<Case>('POST', route('/api/cases/{case_id}/approve', { case_id: id }), body),
    reject: (id, body) => request<Case>('POST', route('/api/cases/{case_id}/reject', { case_id: id }), body),
    correctPlate: (id, body) => request<Case>('PUT', route('/api/cases/{case_id}/plate', { case_id: id }), body),
    owner: (id) => request<OwnerLookup>('GET', route('/api/cases/{case_id}/owner', { case_id: id })),
    caseEvents: (id) => request<CaseEvent[]>('GET', route('/api/cases/{case_id}/events', { case_id: id })),
    fineRules: () => request<FineRule[]>('GET', route('/api/fine-rules')),
    issueDecision: (caseId, body) => request<Decision>('POST', route('/api/cases/{case_id}/decision', { case_id: caseId }), body),
    decisions: (params = {}) => request<DecisionPage>('GET', route('/api/decisions', {}, { ...params })),
    decision: (id) => request<Decision>('GET', route('/api/decisions/{decision_id}', { decision_id: id })),
    stats: () => request<Stats>('GET', route('/api/stats')),
  }
}
