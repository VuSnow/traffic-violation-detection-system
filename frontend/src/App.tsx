import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { App as AntApp, ConfigProvider, Result } from 'antd'
import viVN from 'antd/locale/vi_VN'
import { useState } from 'react'
import { Route, Routes } from 'react-router'
import { ApiProvider } from './api/ApiContext'
import { ApiError } from './api/ReviewApi'
import type { ReviewApi } from './api/ReviewApi'
import { AuthProvider, ME_KEY, RequireAuth, RequireRole } from './auth/AuthContext'
import { AppLayout } from './layout/AppLayout'
import { CamerasPage } from './pages/CamerasPage'
import { CaseDetailPage } from './pages/CaseDetailPage'
import { CasesPage } from './pages/CasesPage'
import { DashboardPage } from './pages/DashboardPage'
import { DecisionPage } from './pages/DecisionPage'
import { DecisionsPage } from './pages/DecisionsPage'
import { LoginPage } from './pages/LoginPage'
import { SegmentDetailPage } from './pages/SegmentDetailPage'
import { SegmentsPage } from './pages/SegmentsPage'
import { SimulatorPage } from './pages/SimulatorPage'
import { theme } from './theme'

function makeQueryClient(): QueryClient {
  const client: QueryClient = new QueryClient({
    // An expired session on any request returns the interface to the login page.
    queryCache: new QueryCache({
      onError: (error) => {
        if (error instanceof ApiError && error.status === 401) client.setQueryData(ME_KEY, null)
      },
    }),
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  })
  return client
}

/** The whole interface, inside a router (BrowserRouter in main.tsx, MemoryRouter in tests). */
export function App({ api, loginHint }: { api: ReviewApi; loginHint?: string }) {
  const [queryClient] = useState(makeQueryClient)
  return (
    <ConfigProvider locale={viVN} theme={theme}>
      <AntApp>
        <QueryClientProvider client={queryClient}>
          <ApiProvider api={api}>
            <AuthProvider>
              <Routes>
                <Route path="/login" element={<LoginPage hint={loginHint} />} />
                <Route element={<RequireAuth />}>
                  <Route element={<AppLayout />}>
                    <Route index element={<DashboardPage />} />
                    <Route path="segments" element={<SegmentsPage />} />
                    <Route path="segments/:segmentId" element={<SegmentDetailPage />} />
                    <Route path="cases" element={<CasesPage />} />
                    <Route path="cases/:caseId" element={<CaseDetailPage />} />
                    <Route path="cameras" element={<CamerasPage />} />
                    <Route element={<RequireRole role="authority" />}>
                      <Route path="decisions" element={<DecisionsPage />} />
                      <Route path="decisions/:decisionId" element={<DecisionPage />} />
                      <Route path="simulator" element={<SimulatorPage />} />
                    </Route>
                    <Route path="*" element={<Result status="404" title="404" subTitle="Không có trang này" />} />
                  </Route>
                </Route>
              </Routes>
            </AuthProvider>
          </ApiProvider>
        </QueryClientProvider>
      </AntApp>
    </ConfigProvider>
  )
}
