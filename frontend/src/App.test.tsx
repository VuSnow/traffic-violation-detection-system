import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../test/renderApp'

describe('login', () => {
  it('sends a visitor without a session to the login page', async () => {
    renderApp('/cases')
    expect(await screen.findByLabelText('Tên đăng nhập')).toBeInTheDocument()
  })

  it('says so when the password is wrong', async () => {
    const { events } = renderApp('/')
    await events.type(await screen.findByLabelText('Tên đăng nhập'), 'truongphong')
    await events.type(screen.getByLabelText('Mật khẩu'), 'sai')
    await events.click(screen.getByRole('button', { name: 'Đăng nhập' }))
    expect(await screen.findByText('Sai tên đăng nhập hoặc mật khẩu')).toBeInTheDocument()
  })

  it('opens the page asked for after logging in', async () => {
    const { events } = renderApp('/cameras')
    await events.type(await screen.findByLabelText('Tên đăng nhập'), 'canbo')
    await events.type(screen.getByLabelText('Mật khẩu'), 'demo')
    await events.click(screen.getByRole('button', { name: 'Đăng nhập' }))
    expect(await screen.findByRole('heading', { name: 'Camera' })).toBeInTheDocument()
  })
})

describe('layout by role', () => {
  it('shows the authority every screen', async () => {
    renderApp('/', { user: 'truongphong' })
    const menu = await screen.findByRole('menu')
    for (const name of ['Tổng quan', 'Video', 'Trường hợp vi phạm', 'Quyết định xử phạt', 'Camera', 'Giả lập camera']) {
      expect(within(menu).getByText(name)).toBeInTheDocument()
    }
  })

  it('hides decisions and the simulator from an officer', async () => {
    renderApp('/', { user: 'canbo' })
    const menu = await screen.findByRole('menu')
    expect(within(menu).getByText('Trường hợp vi phạm')).toBeInTheDocument()
    expect(within(menu).queryByText('Quyết định xử phạt')).toBeNull()
    expect(within(menu).queryByText('Giả lập camera')).toBeNull()
  })

  it('refuses an officer a page of the authority', async () => {
    renderApp('/simulator', { user: 'canbo' })
    expect(await screen.findByText('Bạn không có quyền xem trang này')).toBeInTheDocument()
  })

  it('shows the account in the sidebar and logs out', async () => {
    const { events } = renderApp('/', { user: 'truongphong' })
    expect(await screen.findByText('Nguyễn Văn An')).toBeInTheDocument()
    expect(screen.getByText('Đội trưởng')).toBeInTheDocument()
    await events.click(screen.getByRole('button', { name: /Đăng xuất/ }))
    expect(await screen.findByLabelText('Tên đăng nhập')).toBeInTheDocument()
  })
})
