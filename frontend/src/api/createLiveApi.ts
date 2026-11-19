import type { ReviewApi } from './ReviewApi'
import type { FixtureOptions } from './fixture/createFixtureApi'
import { createFixtureApi } from './fixture/createFixtureApi'
import { createHttpApi } from './http/createHttpApi'
import type { Account } from './types'

/**
 * The interface while the review API is built: the routes it has go to it, the others to the fixture. The fixture
 * acts for an account of the same role as the real one, so its pages follow the real role. So far the API has the
 * accounts (Part 6), the cameras and the segments (Part 7); the cases, the register and the decisions are Part 8's.
 */
export function createLiveApi(options: { origin?: string; fixture?: Omit<FixtureOptions, 'session' | 'user'> } = {}): ReviewApi {
  let fixtureUser: string | null = null
  const fixture = createFixtureApi({
    ...options.fixture,
    session: { get: () => fixtureUser, set: (username) => (fixtureUser = username) },
  })
  const real = createHttpApi(options.origin)
  const actAs = (account: Account) => {
    fixtureUser = account.role === 'authority' ? 'truongphong' : 'canbo'
    return account
  }

  return {
    ...fixture,
    login: async (username, password) => actAs(await real.login(username, password)),
    me: async () => actAs(await real.me()),
    logout: async () => {
      await real.logout()
      fixtureUser = null
    },
    cameras: real.cameras,
    segments: real.segments,
    segment: real.segment,
    segmentVideoUrl: real.segmentVideoUrl,
    uploadSegment: real.uploadSegment,
  }
}
