import { useEffect, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Button, Dropdown, Flex, Grid, Layout, Menu, Select, Tag, Typography } from 'antd'
import { LogoutOutlined, MenuOutlined, UserOutlined } from '@ant-design/icons'
import { useQuery } from '@tanstack/react-query'
import { listBranches, listRegions } from '@/api/branches'
import { useAuth } from '@/auth/AuthContext'
import { useScope } from '@/auth/ScopeContext'
import { ROLE_LABELS } from '@/auth/roles'
import { appRoutes } from '@/routes'

const { Header, Sider, Content } = Layout

export default function MainLayout() {
  const { user, logout } = useAuth()
  const { regionId, branchId, setRegionId, setBranchId } = useScope()
  const navigate = useNavigate()
  const location = useLocation()
  const screens = Grid.useBreakpoint()
  const isMobile = !screens.lg
  const [collapsed, setCollapsed] = useState(false)

  useEffect(() => setCollapsed(isMobile), [isMobile])

  const regions = useQuery({ queryKey: ['regions'], queryFn: listRegions })
  const branchOptions = useQuery({
    queryKey: ['branch-options', regionId],
    queryFn: () => listBranches({ region_id: regionId, limit: 100, skip: 0 }),
  })

  const menuRoutes = appRoutes.filter((r) => r.inMenu !== false && user && r.roles.includes(user.role))
  const selectedKey = menuRoutes.find((r) => location.pathname === `/${r.path}` || location.pathname.startsWith(`/${r.path}/`))?.path

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <a href="#main" className="skip-link">Перейти к содержимому</a>

      <Sider
        width={240}
        collapsedWidth={isMobile ? 0 : 72}
        collapsed={collapsed}
        trigger={null}
        theme="light"
        style={isMobile ? { position: 'fixed', top: 0, bottom: 0, left: 0, zIndex: 100, boxShadow: collapsed ? 'none' : '2px 0 8px rgba(0,0,0,.12)' } : { borderRight: '1px solid #e3e8f0' }}
      >
        <div style={{ height: 56, display: 'flex', alignItems: 'center', padding: '0 20px', fontWeight: 700, color: '#0b5cc7', fontSize: 18, whiteSpace: 'nowrap', overflow: 'hidden' }}>
          {collapsed && !isMobile ? 'ПЭ' : 'Почта.Энерго'}
        </div>
        <Menu
          mode="inline"
          selectedKeys={selectedKey ? [selectedKey] : []}
          items={menuRoutes.map((r) => ({ key: r.path, icon: r.icon, label: r.label }))}
          onClick={({ key }) => {
            navigate(`/${key}`)
            if (isMobile) setCollapsed(true)
          }}
          style={{ borderInlineEnd: 'none' }}
        />
      </Sider>

      <Layout>
        <Header style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '0 16px', borderBottom: '1px solid #e3e8f0', lineHeight: 'normal' }}>
          <Button
            type="text"
            aria-label={collapsed ? 'Открыть меню' : 'Свернуть меню'}
            icon={<MenuOutlined />}
            onClick={() => setCollapsed((c) => !c)}
          />
          {!isMobile && (
            <>
              <Select
                aria-label="Регион"
                placeholder="Все регионы"
                allowClear
                showSearch
                optionFilterProp="label"
                style={{ width: 230 }}
                value={regionId}
                loading={regions.isLoading}
                options={(regions.data ?? []).map((r) => ({ value: r.id, label: r.name }))}
                onChange={(v) => setRegionId(v)}
              />
              <Select
                aria-label="Отделение"
                placeholder="Все отделения"
                allowClear
                showSearch
                optionFilterProp="label"
                style={{ width: 230 }}
                value={branchId}
                loading={branchOptions.isLoading}
                options={(branchOptions.data?.items ?? []).map((b) => ({ value: b.id, label: b.name }))}
                onChange={(v) => setBranchId(v)}
              />
            </>
          )}
          <div style={{ flex: 1 }} />
          <Dropdown
            trigger={['click']}
            menu={{ items: [{ key: 'logout', icon: <LogoutOutlined />, label: 'Выйти', onClick: logout }] }}
          >
            <Button type="text" aria-label="Меню пользователя">
              <Flex align="center" gap={8}>
                <UserOutlined />
                {!isMobile && <Typography.Text>{user?.email}</Typography.Text>}
                {user && <Tag color="blue" style={{ margin: 0 }}>{ROLE_LABELS[user.role]}</Tag>}
              </Flex>
            </Button>
          </Dropdown>
        </Header>

        <Content id="main" style={{ padding: isMobile ? 12 : 24 }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  )
}
