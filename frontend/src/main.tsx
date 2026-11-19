import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { App } from './App'
import { createFixtureApi } from './api/fixture/createFixtureApi'
import './styles.css'

// The static interface: an in-memory API, with the session kept for the browser tab.
const KEY = 'tvd-fixture-user'
const api = createFixtureApi({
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

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <App api={api} loginHint="Giao diện tĩnh, dữ liệu giả: đăng nhập truongphong / demo (người có thẩm quyền) hoặc canbo / demo (cán bộ)." />
    </BrowserRouter>
  </StrictMode>,
)
