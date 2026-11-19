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
