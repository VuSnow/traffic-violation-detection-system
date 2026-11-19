import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import type { ReviewApi } from './ReviewApi'

const ApiContext = createContext<ReviewApi | null>(null)

export function ApiProvider({ api, children }: { api: ReviewApi; children: ReactNode }) {
  return <ApiContext.Provider value={api}>{children}</ApiContext.Provider>
}

export function useApi(): ReviewApi {
  const api = useContext(ApiContext)
  if (!api) throw new Error('useApi needs an ApiProvider')
  return api
}
