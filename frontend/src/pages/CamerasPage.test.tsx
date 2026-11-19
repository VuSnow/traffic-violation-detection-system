import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../../test/renderApp'

describe('cameras', () => {
  it('lists each camera with its location, rules, motion and frame size', async () => {
    renderApp('/cameras', { user: 'canbo' })
    const row = (await screen.findByText('Camera C – Ngã tư Hoà Bình')).closest('tr')!
    expect(within(row).getByText('Ngã tư Hoà Bình – Lê Lợi, phường Trung Tâm, Thành phố Demo')).toBeInTheDocument()
    expect(within(row).getByText('Vượt đèn đỏ')).toBeInTheDocument()
    expect(within(row).getByText('Cố định')).toBeInTheDocument()
    expect(within(row).getByText('1280 × 720')).toBeInTheDocument()
    expect(within(row).getByText('Đã cấu hình')).toBeInTheDocument()
  })

  it('says which camera the detection service does not have', async () => {
    renderApp('/cameras', { user: 'canbo' })
    const row = (await screen.findByText('Camera Quảng trường')).closest('tr')!
    expect(within(row).getByText('Chưa có trong hệ thống phát hiện')).toBeInTheDocument()
  })
})
