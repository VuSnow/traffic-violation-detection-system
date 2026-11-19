import { render } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { App } from '../src/App'
import { createFixtureApi } from '../src/api/fixture/createFixtureApi'
import type { ReviewApi } from '../src/api/ReviewApi'

/** The fixture's clock in tests: 19/11/2026 14:00 in +07:00. */
export const NOW = new Date('2026-11-19T07:00:00Z')

export function fixtureApi(user?: 'truongphong' | 'canbo'): ReviewApi {
  return createFixtureApi({ now: () => NOW, latencyMs: 0, user })
}

/** Renders the whole app at `path`, logged in as `user` when given. */
export function renderApp(path: string, options: { user?: 'truongphong' | 'canbo'; api?: ReviewApi } = {}) {
  const api = options.api ?? fixtureApi(options.user)
  const events = userEvent.setup()
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <App api={api} />
    </MemoryRouter>,
  )
  return { api, events, ...view }
}
