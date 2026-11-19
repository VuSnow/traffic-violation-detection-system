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
