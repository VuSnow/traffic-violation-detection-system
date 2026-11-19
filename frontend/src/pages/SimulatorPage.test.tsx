import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../../test/renderApp'

describe('camera simulator', () => {
  it('says it is a simulator', async () => {
    renderApp('/simulator', { user: 'truongphong' })
    expect(await screen.findByText(/giả lập thiết bị ghi hình/)).toBeInTheDocument()
  })

  it('asks for a file before sending', async () => {
    const { events } = renderApp('/simulator', { user: 'truongphong' })
    await events.click(await screen.findByRole('button', { name: /Gửi video/ }))
    expect(await screen.findByText('Chọn một tệp video')).toBeInTheDocument()
  })

  it('sends a clip and links to the new segment', async () => {
    const { events } = renderApp('/simulator', { user: 'truongphong' })
    await screen.findByRole('button', { name: /Gửi video/ })
    const input = document.querySelector<HTMLInputElement>('input[type="file"]')!
    await events.upload(input, new File(['clip'], 'cam-c.mp4', { type: 'video/mp4' }))
    await events.click(screen.getByRole('button', { name: /Gửi video/ }))
    const link = await screen.findByRole('link', { name: 'Xem Video #10' })
    expect(link).toHaveAttribute('href', '/segments/10')
  })
})
