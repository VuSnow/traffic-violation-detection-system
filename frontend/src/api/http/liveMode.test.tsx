import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { fixtureApi } from '../../../test/renderApp'
import { useMockApi } from '../../../test/msw'
import { App } from '../../App'
import type { Account } from '../types'
import { createHttpApi } from './createHttpApi'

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
    http.get('/api/stats', async () => HttpResponse.json(await sample().stats())),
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
      <App api={createHttpApi()} />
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
      <App api={createHttpApi()} />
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

// Answers shaped as the contract says, taken from the fixture, then marked so that the page shows they came from the API.
function sample() {
  return fixtureApi('truongphong')
}

describe('the interface on the real case, register and decision routes (Part 8)', () => {
  it("shows the API's figures on the dashboard", async () => {
    const stats = await sample().stats()
    server.use(http.get('/api/stats', () => HttpResponse.json({ ...stats, cases_by_status: { ...stats.cases_by_status, pending: 42 } })))
    renderLiveAt('/', OFFICER)
    expect(within(await screen.findByRole('group', { name: 'Chờ duyệt' })).getByText('42')).toBeInTheDocument()
  })

  it('lists the cases the API has', async () => {
    const page = await sample().cases({ status: 'pending' })
    server.use(
      http.get('/api/cameras', () => HttpResponse.json([CAMERA])),
      http.get('/api/cases', () =>
        HttpResponse.json({ ...page, items: [{ ...page.items[0], id: 805, camera_name: 'Camera thật' }], total: 1 }),
      ),
    )
    renderLiveAt('/cases', OFFICER)
    expect(await screen.findByText('Trường hợp #805')).toBeInTheDocument()
  })

  it('approves a case through the API and shows the owner the register answers', async () => {
    const fixture = sample()
    const pending = { ...(await fixture.getCase(1)), id: 805 }
    const approved = { ...(await fixture.approve(1, { plate: pending.ocr_text!, notes: null })), id: 805 }
    const lookup = await fixture.owner(1)
    let current = pending
    let sent: unknown = null
    server.use(
      http.get('/api/cases/805', () => HttpResponse.json(current)),
      http.post('/api/cases/805/approve', async ({ request }) => {
        sent = await request.json()
        current = approved
        return HttpResponse.json(approved)
      }),
      http.get('/api/cases/805/owner', () => HttpResponse.json({ ...lookup, owner: { ...lookup.owner!, full_name: 'Trần Thị Sổ' } })),
      http.get('/api/cases/805/events', () => HttpResponse.json([])),
    )
    const events = renderLiveAt('/cases/805', { ...OFFICER, role: 'authority' })
    await events.click(await screen.findByRole('button', { name: 'Xác nhận' }))
    expect(await screen.findByText('Trần Thị Sổ')).toBeInTheDocument()
    expect(sent).toEqual({ plate: pending.ocr_text, notes: null })
  })

  it('shows a decision the API issued', async () => {
    const decision = await sample().decision(1)
    server.use(http.get('/api/decisions/3', () => HttpResponse.json({ ...decision, id: 3, number: '7/QĐ-XPHC' })))
    renderLiveAt('/decisions/3', { ...OFFICER, role: 'authority' })
    expect(await screen.findByText('Số: 7/QĐ-XPHC')).toBeInTheDocument()
  })
})
