import { screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { renderApp } from '../../test/renderApp'
import { LEGAL_BASES } from '../api/fixture/data'

describe('decisions', () => {
  it('lists decisions newest first', async () => {
    renderApp('/decisions', { user: 'truongphong' })
    await screen.findByText('2/QĐ-XPHC')
    const rows = screen.getAllByRole('row').slice(1)
    expect(within(rows[0]).getByText('2/QĐ-XPHC')).toBeInTheDocument()
    expect(within(rows[0]).getByText('Vũ Thị Mai')).toBeInTheDocument()
    expect(within(rows[0]).getByText('5.000.000 đ')).toBeInTheDocument()
    expect(within(rows[1]).getByText('1/QĐ-XPHC')).toBeInTheDocument()
  })

  it('opens a decision from the list', async () => {
    const { events } = renderApp('/decisions', { user: 'truongphong' })
    await events.click(await screen.findByText('1/QĐ-XPHC'))
    expect(await screen.findByText('Số: 1/QĐ-XPHC')).toBeInTheDocument()
  })
})

describe('the decision page', () => {
  it('carries the heading, the legal bases, the person fined, the act and the amount in words', async () => {
    renderApp('/decisions/1', { user: 'truongphong' })
    expect(await screen.findByText('Số: 1/QĐ-XPHC')).toBeInTheDocument()
    expect(screen.getByText('CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM')).toBeInTheDocument()
    for (const basis of LEGAL_BASES) expect(screen.getByText(basis)).toBeInTheDocument()
    expect(screen.getByText('Hoàng Đức Long')).toBeInTheDocument()
    expect(screen.getByText(/Nút giao Trần Phú – Nguyễn Trãi/)).toBeInTheDocument()
    expect(screen.getByText('Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP')).toBeInTheDocument()
    expect(screen.getByText(/19\.000\.000 đồng/)).toBeInTheDocument()
    expect(screen.getByText(/Mười chín triệu đồng/)).toBeInTheDocument()
  })

  it('names the issuer under the signature and marks the page as a demo', async () => {
    renderApp('/decisions/1', { user: 'truongphong' })
    const signature = within(await screen.findByLabelText('Chữ ký người ra quyết định'))
    expect(signature.getByText('Nguyễn Văn An')).toBeInTheDocument()
    expect(signature.getByText('ĐỘI TRƯỞNG')).toBeInTheDocument()
    expect(screen.getAllByText('BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ').length).toBeGreaterThan(0)
  })

  it('prints with the browser', async () => {
    const print = vi.spyOn(window, 'print').mockImplementation(() => {})
    const { events } = renderApp('/decisions/1', { user: 'truongphong' })
    await events.click(await screen.findByRole('button', { name: /In \/ Lưu PDF/ }))
    expect(print).toHaveBeenCalled()
    print.mockRestore()
  })
})
