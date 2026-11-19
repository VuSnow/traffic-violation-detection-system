// The review API over HTTP, route by route as the backend gains them (design, Section 12). The browser talks to one
// origin only (nginx, or Vite's proxy in development), so the session cookie travels with every request.
import { ApiError } from '../ReviewApi'
import type { ReviewApi, SegmentUpload } from '../ReviewApi'
import type { paths } from '../schema'
import type { Account, Camera, Segment, SegmentDetail, SegmentPage } from '../types'

/** The operations the review API has so far: Part 6's and Part 7's. */
export type HttpApi = Pick<
  ReviewApi,
  'login' | 'logout' | 'me' | 'cameras' | 'segments' | 'segment' | 'segmentVideoUrl' | 'uploadSegment'
>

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

export function createHttpApi(origin: string = window.location.origin): HttpApi {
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
  }
}
