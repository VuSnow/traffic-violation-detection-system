import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../../test/renderApp'

async function dialog() {
  return within(await screen.findByRole('dialog'))
}

describe('a case, for an officer', () => {
  it('shows the evidence without review actions', async () => {
    renderApp('/cases/1', { user: 'canbo' })
    expect(await screen.findByRole('heading', { name: /Trường hợp #1/ })).toBeInTheDocument()
    expect(document.querySelector('video')).toHaveAttribute('src', '/fixtures/clip.mp4')
    for (const name of ['Trước vi phạm', 'Lúc vi phạm', 'Sau vi phạm', 'Ảnh biển số']) {
      expect(screen.getByRole('img', { name })).toBeInTheDocument()
    }
    expect(screen.getByText('Crossed the stop line while the through signal was red.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Xác nhận' })).toBeNull()
  })

  it("says a decided case's decision was issued, without its number or amount", async () => {
    renderApp('/cases/7', { user: 'canbo' })
    expect(await screen.findByText('Ban hành quyết định')).toBeInTheDocument()
    expect(screen.queryByText(/QĐ-XPHC/)).toBeNull()
  })

  it('never shows an officer the owner', async () => {
    renderApp('/cases/5', { user: 'canbo' })
    await screen.findByRole('heading', { name: /Trường hợp #5/ })
    expect(screen.queryByText('Chủ phương tiện')).toBeNull()
  })
})

describe('a pending case, for the authority', () => {
  it('prefills the plate the OCR read', async () => {
    renderApp('/cases/1', { user: 'truongphong' })
    expect(await screen.findByLabelText('Biển số xác nhận')).toHaveValue('30G88123')
  })

  it('offers an uncertain reading only as a suggestion', async () => {
    const { events } = renderApp('/cases/2', { user: 'truongphong' })
    const input = await screen.findByLabelText('Biển số xác nhận')
    expect(input).toHaveValue('')
    expect(screen.getByText('Biển số chỉ là gợi ý, cần kiểm tra')).toBeInTheDocument()
    await events.click(screen.getByRole('button', { name: /Dùng gợi ý/ }))
    expect(input).toHaveValue('29B17721')
  })

  it('refuses a plate that is too short', async () => {
    const { events } = renderApp('/cases/1', { user: 'truongphong' })
    const input = await screen.findByLabelText('Biển số xác nhận')
    await events.clear(input)
    await events.type(input, 'AB1')
    await events.click(screen.getByRole('button', { name: 'Xác nhận' }))
    expect(await screen.findByText('Biển số cần từ 5 đến 12 chữ cái hoặc chữ số')).toBeInTheDocument()
  })

  it('warns about a plate that does not look Vietnamese', async () => {
    const { events } = renderApp('/cases/1', { user: 'truongphong' })
    const input = await screen.findByLabelText('Biển số xác nhận')
    await events.clear(input)
    await events.type(input, 'AB12345X')
    expect(await screen.findByText('Biển số không theo mẫu biển số Việt Nam')).toBeInTheDocument()
  })

  it('approves and looks the owner up in the register', async () => {
    const { events } = renderApp('/cases/1', { user: 'truongphong' })
    await events.click(await screen.findByRole('button', { name: 'Xác nhận' }))
    expect(await screen.findByText('Lê Minh Tuấn')).toBeInTheDocument()
    expect(screen.getByText('Toyota Vios')).toBeInTheDocument()
    expect(screen.getAllByText('Đã xác nhận').length).toBeGreaterThan(0)
  })

  it('needs a reason to reject, then deletes the evidence', async () => {
    const { events } = renderApp('/cases/4', { user: 'truongphong' })
    await events.click(await screen.findByRole('button', { name: 'Bác bỏ' }))
    const modal = await dialog()
    await events.click(modal.getByRole('button', { name: 'Bác bỏ trường hợp' }))
    expect(await modal.findByText('Nhập lý do')).toBeInTheDocument()
    await events.type(modal.getByLabelText('Lý do'), 'Xe dừng đúng vạch')
    await events.click(modal.getByRole('button', { name: 'Bác bỏ trường hợp' }))
    expect(await screen.findByText('Bằng chứng đã được xoá sau khi bác bỏ.')).toBeInTheDocument()
    expect(screen.getByText('Xe dừng đúng vạch')).toBeInTheDocument()
  })

  it('can only reject a bicycle', async () => {
    renderApp('/cases/10', { user: 'truongphong' })
    expect(await screen.findByText('Xe đạp không có biển số nên chỉ có thể bác bỏ.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Xác nhận' })).toBeDisabled()
  })
})

describe('an approved case, for the authority', () => {
  it('says the owner was not found, and searches again after the plate is corrected', async () => {
    const { events } = renderApp('/cases/6', { user: 'truongphong' })
    expect(await screen.findByText('Không tìm thấy chủ phương tiện')).toBeInTheDocument()
    await events.click(screen.getByRole('button', { name: /Sửa biển số/ }))
    const modal = await dialog()
    const input = modal.getByLabelText('Biển số mới')
    await events.clear(input)
    await events.type(input, '29B1-772.10')
    await events.click(modal.getByRole('button', { name: 'Lưu và tra cứu lại' }))
    expect(await screen.findByText('Lê Minh Tuấn')).toBeInTheDocument()
  })

  it("warns when the register's vehicle type differs from the detected one", async () => {
    renderApp('/cases/11', { user: 'truongphong' })
    expect(await screen.findByText(/Loại xe trong đăng ký khác loại xe hệ thống phát hiện/)).toBeInTheDocument()
  })

  it('withdraws the approval with a reason', async () => {
    const { events } = renderApp('/cases/5', { user: 'truongphong' })
    await events.click(await screen.findByRole('button', { name: /Thu hồi xác nhận/ }))
    const modal = await dialog()
    await events.type(modal.getByLabelText('Lý do'), 'Xác nhận nhầm')
    await events.click(modal.getByRole('button', { name: 'Thu hồi' }))
    expect(await screen.findByText('Bằng chứng đã được xoá sau khi bác bỏ.')).toBeInTheDocument()
  })

  it('offers the middle of the legal range and refuses an amount outside it', async () => {
    const { events } = renderApp('/cases/5', { user: 'truongphong' })
    await events.click(await screen.findByRole('button', { name: /Lập quyết định/ }))
    const modal = await dialog()
    expect(modal.getByText('Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP')).toBeInTheDocument()
    const amount = modal.getByLabelText('Số tiền phạt (đồng)')
    expect(amount).toHaveValue('19.000.000')
    await events.clear(amount)
    await events.type(amount, '25000000')
    await events.click(modal.getByRole('button', { name: 'Ban hành quyết định' }))
    expect(await modal.findByText('Số tiền phải từ 18.000.000 đ đến 20.000.000 đ')).toBeInTheDocument()
  })

  it('issues the decision', async () => {
    const { events } = renderApp('/cases/5', { user: 'truongphong' })
    await events.click(await screen.findByRole('button', { name: /Lập quyết định/ }))
    const modal = await dialog()
    await events.click(modal.getByRole('button', { name: 'Ban hành quyết định' }))
    expect(await screen.findByText('Đã ban hành quyết định 3/QĐ-XPHC')).toBeInTheDocument()
  })
})

describe('a decided case', () => {
  it('links to its decision and shows its history', async () => {
    renderApp('/cases/7', { user: 'truongphong' })
    expect(await screen.findByRole('link', { name: '1/QĐ-XPHC' })).toHaveAttribute('href', '/decisions/1')
    expect(await screen.findByText(/Ban hành quyết định 1\/QĐ-XPHC/)).toBeInTheDocument()
  })
})
