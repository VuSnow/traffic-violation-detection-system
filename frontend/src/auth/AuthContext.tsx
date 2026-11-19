import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Result, Spin } from 'antd'
import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import { useApi } from '../api/ApiContext'
import { ApiError } from '../api/ReviewApi'
import type { Account, Role } from '../api/types'

interface Auth {
  user: Account | null
  loading: boolean
  login(username: string, password: string): Promise<void>
  logout(): Promise<void>
}

const AuthContext = createContext<Auth | null>(null)

export const ME_KEY = ['me']

export function AuthProvider({ children }: { children: ReactNode }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const me = useQuery({
    queryKey: ME_KEY,
    queryFn: async () => {
      try {
        return await api.me()
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    staleTime: Infinity,
    retry: false,
  })

  const auth: Auth = {
    user: me.data ?? null,
    loading: me.isPending,
    async login(username, password) {
      const account = await api.login(username, password)
      queryClient.setQueryData(ME_KEY, account)
    },
    async logout() {
      await api.logout()
      queryClient.setQueryData(ME_KEY, null)
      queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== ME_KEY[0] })
    },
  }
  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>
}

export function useAuth(): Auth {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth needs an AuthProvider')
  return auth
}

/** The logged-in account, for pages behind RequireAuth. */
export function useUser(): Account {
  const { user } = useAuth()
  if (!user) throw new Error('useUser needs a logged-in account')
  return user
}

export function RequireAuth() {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Spin fullscreen />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  return <Outlet />
}

export function RequireRole({ role }: { role: Role }) {
  const { user } = useAuth()
  if (user?.role !== role) return <Result status="403" title="403" subTitle="Bạn không có quyền xem trang này" />
  return <Outlet />
}
