import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../../test/renderApp'

async function tile(name: string) {
  return within(await screen.findByRole('group', { name }))
}

describe('dashboard', () => {
  it('counts cases by status and the segments in progress', async () => {
    renderApp('/', { user: 'canbo' })
    expect((await tile('Chờ duyệt')).getByText('6')).toBeInTheDocument()
    expect((await tile('Đã xác nhận')).getByText('3')).toBeInTheDocument()
    expect((await tile('Video đang xử lý')).getByText('3')).toBeInTheDocument()
  })

  it('gives decision figures to the authority only', async () => {
    renderApp('/', { user: 'canbo' })
    await screen.findByRole('group', { name: 'Chờ duyệt' })
    expect(screen.queryByRole('group', { name: 'Quyết định đã ban hành' })).toBeNull()
  })

  it('shows the authority the decisions issued and their total', async () => {
    renderApp('/', { user: 'truongphong' })
    expect((await tile('Quyết định đã ban hành')).getByText('2')).toBeInTheDocument()
    expect((await tile('Tổng tiền phạt')).getByText('24.000.000 đ')).toBeInTheDocument()
  })

  it('opens the pending cases from their count', async () => {
    const { events } = renderApp('/', { user: 'canbo' })
    await events.click(await screen.findByRole('link', { name: /Chờ duyệt/ }))
    expect(await screen.findByRole('heading', { name: 'Trường hợp vi phạm' })).toBeInTheDocument()
    expect(await screen.findByText('Trường hợp #12')).toBeInTheDocument()
    expect(screen.queryByText('Trường hợp #11')).toBeNull()
  })

  it('charts the cases of the last 14 days, with a table of the same figures', async () => {
    const { events } = renderApp('/', { user: 'canbo' })
    const chart = await screen.findByRole('group', { name: 'Số trường hợp theo ngày, 14 ngày gần nhất' })
    expect(within(chart).getAllByRole('button')).toHaveLength(14)
    await events.click(screen.getByRole('button', { name: 'Xem dạng bảng' }))
    const table = screen.getByRole('table', { name: 'Số trường hợp theo ngày' })
    expect(within(table).getAllByRole('row')).toHaveLength(15)
    expect(within(table).getByRole('row', { name: '18/11/2026 3' })).toBeInTheDocument()
  })

  it('shows the value of a day on hover', async () => {
    const { events } = renderApp('/', { user: 'canbo' })
    const chart = await screen.findByRole('group', { name: 'Số trường hợp theo ngày, 14 ngày gần nhất' })
    await events.hover(within(chart).getByRole('button', { name: '18/11/2026: 3 trường hợp' }))
    expect(within(chart).getByRole('tooltip')).toHaveTextContent('3 trường hợp18/11/2026')
  })

  it('counts cases by camera', async () => {
    renderApp('/', { user: 'canbo' })
    const byCamera = await screen.findByRole('group', { name: 'Theo camera' })
    expect(within(byCamera).getByRole('listitem', { name: 'Camera C – Ngã tư Hoà Bình: 6' })).toBeInTheDocument()
  })
})
