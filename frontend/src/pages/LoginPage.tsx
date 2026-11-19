import { Alert, Button, Card, Form, Input, Typography } from 'antd'
import { useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import { ApiError } from '../api/ReviewApi'
import { useAuth } from '../auth/AuthContext'
import { errorMessage } from '../lib/errors'

interface Fields {
  username: string
  password: string
}

export function LoginPage({ hint }: { hint?: string }) {
  const { user, login } = useAuth()
  const location = useLocation()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const from = (location.state as { from?: string } | null)?.from ?? '/'
  if (user) return <Navigate to={from} replace />

  async function submit(fields: Fields) {
    setBusy(true)
    setError(null)
    try {
      await login(fields.username.trim(), fields.password)
    } catch (caught) {
      setError(caught instanceof ApiError && caught.status === 401 ? 'Sai tên đăng nhập hoặc mật khẩu' : errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-page">
      <Card className="login-card">
        <div className="login-brand">
          <div className="brand-mark">TVD</div>
          <Typography.Title level={3} style={{ margin: '12px 0 4px' }}>
            Đăng nhập
          </Typography.Title>
          <Typography.Text type="secondary">Hệ thống xử lý vi phạm giao thông qua camera</Typography.Text>
        </div>
        {error && <Alert type="error" title={error} showIcon style={{ marginBottom: 16 }} />}
        <Form<Fields> layout="vertical" onFinish={submit} requiredMark={false} disabled={busy}>
          <Form.Item label="Tên đăng nhập" name="username" rules={[{ required: true, message: 'Nhập tên đăng nhập' }]}>
            <Input autoComplete="username" autoFocus />
          </Form.Item>
          <Form.Item label="Mật khẩu" name="password" rules={[{ required: true, message: 'Nhập mật khẩu' }]}>
            <Input.Password autoComplete="current-password" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>
            Đăng nhập
          </Button>
        </Form>
        {hint && <Alert type="info" title={hint} style={{ marginTop: 16 }} />}
      </Card>
    </div>
  )
}
