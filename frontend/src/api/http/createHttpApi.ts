// The review API over HTTP, route by route as the backend gains them (design, Section 12). The browser talks to one
// origin only (nginx, or Vite's proxy in development), so the session cookie travels with every request.
import { ApiError } from '../ReviewApi'
import type { ReviewApi } from '../ReviewApi'
import type { paths } from '../schema'
import type { Account } from '../types'

/** The operations the review API has so far: Part 6's. */
export type HttpApi = Pick<ReviewApi, 'login' | 'logout' | 'me'>

type Method = 'GET' | 'POST' | 'PUT'

export function createHttpApi(origin: string = window.location.origin): HttpApi {
  // Only paths of the contract compile here.
  async function request<T>(method: Method, path: keyof paths, body?: unknown): Promise<T> {
    const response = await fetch(new URL(path, origin), {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    if (!response.ok) {
      let detail = response.statusText || `HTTP ${response.status}`
      try {
        const data = (await response.json()) as { detail?: unknown }
        if (typeof data.detail === 'string') detail = data.detail
      } catch {
        // not JSON: keep the status text
      }
      throw new ApiError(response.status, detail)
    }
    if (response.status === 204) return undefined as T
    return (await response.json()) as T
  }

  return {
    login: (username, password) => request<Account>('POST', '/api/auth/login', { username, password }),
    logout: () => request<void>('POST', '/api/auth/logout'),
    me: () => request<Account>('GET', '/api/auth/me'),
  }
}
