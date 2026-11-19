import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { App } from './App'
import { createLiveApi } from './api/createLiveApi'
import { createFixtureApi } from './api/fixture/createFixtureApi'
import './styles.css'

// `npm run dev:live` sends what the review API has to it (src/api/createLiveApi.ts). Otherwise the interface is static:
// an in-memory API, with the session kept for the browser tab.
const live = import.meta.env.VITE_REVIEW_API === 'live'
const KEY = 'tvd-fixture-user'
const fixture = () => createFixtureApi({
  session: {
    get: () => {
      try {
        return sessionStorage.getItem(KEY)
      } catch {
        return null
      }
    },
    set: (username) => {
      try {
        if (username) sessionStorage.setItem(KEY, username)
        else sessionStorage.removeItem(KEY)
      } catch {
        // the session then lasts until the page is reloaded
      }
    },
  },
})
const api = live ? createLiveApi() : fixture()
const hint = live
  ? undefined
  : 'Giao diện tĩnh, dữ liệu giả: đăng nhập truongphong / demo (người có thẩm quyền) hoặc canbo / demo (cán bộ).'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <App api={api} loginHint={hint} />
    </BrowserRouter>
  </StrictMode>,
)
