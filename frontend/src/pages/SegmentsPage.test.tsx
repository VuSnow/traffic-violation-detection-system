import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../../test/renderApp'

describe('segments', () => {
  it('lists segments newest first with their state', async () => {
    renderApp('/segments', { user: 'canbo' })
    await screen.findByText('Video #9')
    const rows = screen.getAllByRole('row').slice(1)
    expect(within(rows[0]).getByText('Video #9')).toBeInTheDocument()
    expect(within(rows[0]).getByText('Đã nhận')).toBeInTheDocument()
    expect(within(rows[1]).getByText('Chờ xử lý')).toBeInTheDocument()
  })

  it('shows the stage and progress of a segment being processed, and the reason of a failure', async () => {
    renderApp('/segments', { user: 'canbo' })
    const processing = (await screen.findByText('Video #7')).closest('tr')!
    expect(within(processing).getByText('Đang xử lý')).toBeInTheDocument()
    expect(within(processing).getByText('Theo vết phương tiện · 42%')).toBeInTheDocument()
    const failed = screen.getByText('Video #6').closest('tr')!
    expect(within(failed).getByText('Lỗi')).toBeInTheDocument()
  })

  it('opens a segment with its video and its cases', async () => {
    const { events } = renderApp('/segments', { user: 'canbo' })
    await events.click(await screen.findByText('Video #1'))
    expect(await screen.findByRole('heading', { name: 'Video #1' })).toBeInTheDocument()
    expect(document.querySelector('video')).toHaveAttribute('src', '/fixtures/clip.mp4')
    for (const id of [1, 2, 3]) expect(screen.getByText(`Trường hợp #${id}`)).toBeInTheDocument()
  })

  it('shows why a segment failed', async () => {
    renderApp('/segments/6', { user: 'canbo' })
    expect(await screen.findByText('The video is 1920x1080 but camera rlr_occasions-C expects 1280x720.')).toBeInTheDocument()
  })
})
