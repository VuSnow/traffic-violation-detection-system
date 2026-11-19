import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { App } from './App'
import { createFixtureApi } from './api/fixture/createFixtureApi'
import { createHttpApi } from './api/http/createHttpApi'
import './styles.css'

// `npm run dev:live` speaks to the review API (src/api/http/). Otherwise the interface is static: an in-memory API,
// with the session kept for the browser tab.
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
const api = live ? createHttpApi() : fixture()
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
