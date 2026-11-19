import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { NOW } from '../../test/renderApp'
import { useMockApi } from '../../test/msw'
import { App } from '../App'
import { createLiveApi } from './createLiveApi'
import type { Account } from './types'

const server = useMockApi()

const OFFICER: Account = {
  id: 7,
  username: 'kiemthu',
  full_name: 'Lê Thị Kiểm Thử',
  title: 'Phó đội trưởng',
  unit: 'Đội kiểm thử',
  role: 'officer',
}

// The review API as Part 6 has it: a session after a right password, nothing before.
function partSix(account: Account) {
  let loggedIn = false
  server.use(
    http.get('/api/auth/me', () =>
      loggedIn ? HttpResponse.json(account) : HttpResponse.json({ detail: 'Not logged in' }, { status: 401 }),
    ),
    http.post('/api/auth/login', async ({ request }) => {
      const body = (await request.json()) as { password: string }
      if (body.password !== 'dung') return HttpResponse.json({ detail: 'Wrong username or password' }, { status: 401 })
      loggedIn = true
      return HttpResponse.json(account)
    }),
    http.post('/api/auth/logout', () => {
      loggedIn = false
      return new HttpResponse(null, { status: 204 })
    }),
  )
}

function renderLive() {
  const events = userEvent.setup()
  render(
    <MemoryRouter initialEntries={['/']}>
      <App api={createLiveApi({ fixture: { now: () => NOW, latencyMs: 0 } })} />
    </MemoryRouter>,
  )
  return events
}

async function logIn(events: ReturnType<typeof userEvent.setup>, password: string) {
  await events.type(await screen.findByLabelText('Tên đăng nhập'), 'kiemthu')
  await events.type(screen.getByLabelText('Mật khẩu'), password)
  await events.click(screen.getByRole('button', { name: 'Đăng nhập' }))
}

describe('the interface on the real /api/auth', () => {
  it('logs in through the API and shows the account it answers, with the menu of its role', async () => {
    partSix(OFFICER)
    const events = renderLive()
    await logIn(events, 'dung')
    expect(await screen.findByText('Lê Thị Kiểm Thử')).toBeInTheDocument()
    expect(screen.getByText('Phó đội trưởng')).toBeInTheDocument()
    const menu = screen.getByRole('menu')
    expect(within(menu).queryByText('Quyết định xử phạt')).toBeNull()
    // the pages the API does not have yet still show the fixture's figures
    expect(await screen.findByRole('group', { name: 'Chờ duyệt' })).toBeInTheDocument()
  })

  it("shows the API's refusal of a wrong password", async () => {
    partSix(OFFICER)
    const events = renderLive()
    await logIn(events, 'sai')
    expect(await screen.findByText('Sai tên đăng nhập hoặc mật khẩu')).toBeInTheDocument()
  })

  it('logs out through the API', async () => {
    partSix({ ...OFFICER, role: 'authority' })
    const events = renderLive()
    await logIn(events, 'dung')
    await events.click(await screen.findByRole('button', { name: /Đăng xuất/ }))
    expect(await screen.findByLabelText('Tên đăng nhập')).toBeInTheDocument()
  })
})

const CAMERA = {
  camera_id: 'cam-real', name: 'Camera thật', location: 'Ngã tư thật', active: true,
  in_detection: true, rules: ['red_light'], motion: 'fixed', frame_size: [1280, 720],
}

function segment(id: number, state: string) {
  return {
    id, camera_id: 'cam-real', camera_name: 'Camera thật', recorded_at: '2026-11-19T07:00:00Z', original_filename: 'real.mp4',
    size_bytes: 2048, submitted_via: 'web', submitted_by: { id: 7, full_name: OFFICER.full_name }, state, stage: null,
    progress: null, failure: null, case_count: 0, created_at: '2026-11-19T07:05:00Z', finished_at: null,
  }
}

function renderLiveAt(path: string, account: Account) {
  server.use(http.get('/api/auth/me', () => HttpResponse.json(account)))
  const events = userEvent.setup()
  render(
    <MemoryRouter initialEntries={[path]}>
      <App api={createLiveApi({ fixture: { now: () => NOW, latencyMs: 0 } })} />
    </MemoryRouter>,
  )
  return events
}

describe('the interface on the real segment routes (Part 7)', () => {
  it('lists the segments the API has', async () => {
    server.use(http.get('/api/segments', () => HttpResponse.json({ items: [segment(41, 'received')], total: 1, page: 1, page_size: 20 })))
    renderLiveAt('/segments', OFFICER)
    expect(await screen.findByText('Video #41')).toBeInTheDocument()
    expect(screen.getByText('Camera thật')).toBeInTheDocument()
  })

  it('lists the cameras the API has', async () => {
    server.use(http.get('/api/cameras', () => HttpResponse.json([CAMERA])))
    renderLiveAt('/cameras', OFFICER)
    expect(await screen.findByText('Camera thật')).toBeInTheDocument()
  })

  it('sends a segment from the simulator page through the API', async () => {
    server.use(
      http.get('/api/cameras', () => HttpResponse.json([CAMERA])),
      http.post('/api/segments', () => HttpResponse.json(segment(42, 'received'), { status: 202 })),
    )
    const events = renderLiveAt('/simulator', { ...OFFICER, role: 'authority' })
    await screen.findByRole('button', { name: /Gửi video/ })
    await events.upload(document.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['clip'], 'real.mp4', { type: 'video/mp4' }))
    await events.click(screen.getByRole('button', { name: /Gửi video/ }))
    expect(await screen.findByRole('link', { name: 'Xem Video #42' })).toHaveAttribute('href', '/segments/42')
  })
})
