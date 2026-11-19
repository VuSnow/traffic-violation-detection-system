import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../../test/renderApp'

function dataRows() {
  return screen.getAllByRole('row').slice(1)
}

describe('cases', () => {
  it('lists cases newest first with their status and plate', async () => {
    renderApp('/cases', { user: 'canbo' })
    await screen.findByText('Trường hợp #12')
    const first = dataRows()[0]
    expect(within(first).getByText('Trường hợp #12')).toBeInTheDocument()
    expect(within(first).getByText('Chờ duyệt')).toBeInTheDocument()
    expect(within(first).getByText('30G-900.11')).toBeInTheDocument()
  })

  it('filters by status', async () => {
    const { events } = renderApp('/cases', { user: 'canbo' })
    await screen.findByText('Trường hợp #12')
    // Ant Design hides the radio input itself; the visible button is its label.
    await events.click(screen.getByRole('radio', { name: 'Đã bác bỏ' }).closest('label')!)
    await waitFor(() => expect(dataRows()).toHaveLength(3))
    for (const row of dataRows()) expect(within(row).getByText('Đã bác bỏ')).toBeInTheDocument()
  })

  it('reads the filter from the address, so a link can open a filtered list', async () => {
    renderApp('/cases?status=approved', { user: 'canbo' })
    await screen.findByText('Trường hợp #11')
    expect(dataRows()).toHaveLength(3)
  })

  it('searches by part of a plate', async () => {
    const { events } = renderApp('/cases', { user: 'canbo' })
    await screen.findByText('Trường hợp #12')
    await events.type(screen.getByPlaceholderText('Tìm theo biển số'), '51h{Enter}')
    await waitFor(() => expect(dataRows()).toHaveLength(2))
    expect(screen.getByText('Trường hợp #4')).toBeInTheDocument()
    expect(screen.getByText('Trường hợp #5')).toBeInTheDocument()
  })
})
