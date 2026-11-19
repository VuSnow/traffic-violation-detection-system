import {
  AlertOutlined,
  CameraOutlined,
  CloudUploadOutlined,
  DashboardOutlined,
  FileDoneOutlined,
  LogoutOutlined,
  VideoCameraOutlined,
} from '@ant-design/icons'
import { Button, Layout, Menu, Typography } from 'antd'
import type { MenuProps } from 'antd'
import { Outlet, useLocation, useNavigate } from 'react-router'
import type { Role } from '../api/types'
import { useAuth, useUser } from '../auth/AuthContext'

interface Screen {
  path: string
  label: string
  icon: React.ReactNode
  roles: Role[]
}

// Design, Section 7.
const SCREENS: Screen[] = [
  { path: '/', label: 'Tổng quan', icon: <DashboardOutlined />, roles: ['authority', 'officer'] },
  { path: '/segments', label: 'Video', icon: <VideoCameraOutlined />, roles: ['authority', 'officer'] },
  { path: '/cases', label: 'Trường hợp vi phạm', icon: <AlertOutlined />, roles: ['authority', 'officer'] },
  { path: '/decisions', label: 'Quyết định xử phạt', icon: <FileDoneOutlined />, roles: ['authority'] },
  { path: '/cameras', label: 'Camera', icon: <CameraOutlined />, roles: ['authority', 'officer'] },
  { path: '/simulator', label: 'Giả lập camera', icon: <CloudUploadOutlined />, roles: ['authority'] },
]

function selectedPath(pathname: string): string {
  const match = SCREENS.filter((s) => s.path !== '/' && pathname.startsWith(s.path))
  return match[0]?.path ?? '/'
}

export function AppLayout() {
  const user = useUser()
  const { logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const items: MenuProps['items'] = SCREENS.filter((s) => s.roles.includes(user.role)).map((s) => ({
    key: s.path,
    icon: s.icon,
    label: s.label,
  }))

  return (
    <Layout className="app-layout">
      <Layout.Sider width={236} breakpoint="lg" collapsedWidth={0} className="app-sider">
        <div className="sider-inner">
          <div className="sider-brand">
            <div className="brand-mark">TVD</div>
            <div>
              <div className="brand-name">Xử lý vi phạm</div>
              <div className="brand-sub">Camera giao thông</div>
            </div>
          </div>
          <Menu
            theme="dark"
            mode="inline"
            items={items}
            selectedKeys={[selectedPath(location.pathname)]}
            onClick={({ key }) => navigate(key)}
            className="sider-menu"
          />
          <div className="sider-account">
            <Typography.Text className="account-name">{user.full_name}</Typography.Text>
            <Typography.Text className="account-title">{user.title}</Typography.Text>
            {/* RequireAuth sends the page to the login form once the session is gone. */}
            <Button size="small" ghost icon={<LogoutOutlined />} onClick={() => logout()}>
              Đăng xuất
            </Button>
          </div>
        </div>
      </Layout.Sider>
      <Layout.Content className="app-content">
        <Outlet />
      </Layout.Content>
    </Layout>
  )
}
