import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Alert, Button, Card, Divider, Flex, Form, Input, Typography } from 'antd'
import { LockOutlined, UserOutlined } from '@ant-design/icons'
import { useAuth } from '@/auth/AuthContext'
import { ALL_ROLES, ROLE_LABELS, homePathFor } from '@/auth/roles'
import { errorMessage } from '@/api/client'
import { isMock } from '@/config'

export default function LoginPage() {
  const { user, login, loginAs } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const from = (location.state as { from?: string } | null)?.from

  if (user) return <Navigate to={from && from !== '/login' ? from : homePathFor(user.role)} replace />

  const run = async (fn: () => Promise<void>) => {
    setBusy(true)
    setError(null)
    try {
      await fn()
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Flex align="center" justify="center" style={{ minHeight: '100vh', padding: 16, background: '#f3f6fb' }}>
      <Card style={{ width: 400, maxWidth: '100%' }}>
        <Typography.Title level={3} style={{ marginTop: 0, color: '#0b5cc7' }}>Почта.Энерго</Typography.Title>
        <Typography.Paragraph type="secondary">
          Учёт ресурсов и эксплуатация отделений. Войдите в свою учётную запись.
        </Typography.Paragraph>

        {error && <Alert type="error" showIcon message={error} style={{ marginBottom: 16 }} />}

        <Form layout="vertical" onFinish={(v) => run(() => login(v.username, v.password))} requiredMark={false}>
          <Form.Item label="Логин" name="username" rules={[{ required: true, message: 'Введите логин' }]}>
            <Input prefix={<UserOutlined />} autoComplete="username" autoFocus />
          </Form.Item>
          <Form.Item label="Пароль" name="password" rules={[{ required: true, message: 'Введите пароль' }]}>
            <Input.Password prefix={<LockOutlined />} autoComplete="current-password" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={busy}>Войти</Button>
        </Form>

        {isMock('auth') && (
          <>
            <Divider plain>Демо-вход (моки)</Divider>
            <Flex vertical gap={8}>
              {ALL_ROLES.map((role) => (
                <Button
                  key={role}
                  disabled={busy}
                  onClick={() => run(async () => { await loginAs(role); navigate(homePathFor(role)) })}
                >
                  {ROLE_LABELS[role]}
                </Button>
              ))}
            </Flex>
          </>
        )}
      </Card>
    </Flex>
  )
}
