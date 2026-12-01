import { useState } from 'react'
import { Alert, Button, Form, Input, Modal, Select, Switch, Table, Tag, message } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { listBranches, listRegions } from '@/api/branches'
import { errorMessage } from '@/api/client'
import { createUser, listUsers, setUserActive } from '@/api/users'
import type { Role, User } from '@/api/types'
import { useAuth } from '@/auth/AuthContext'
import { ALL_ROLES, ROLE_LABELS } from '@/auth/roles'
import { PageHeader } from '@/components/PageHeader'
import { EmptyBlock, ErrorBlock } from '@/components/QueryState'
import { useBranchNames } from '@/features/analytics/common'
import { useRegionNames } from '@/features/branches/lookups'
import { NO_DATA } from '@/utils/format'

interface FormValues {
  email: string
  password: string
  role: Role
  region_id?: number
  branch_id?: number
}

export default function UsersPage() {
  const { user: me } = useAuth()
  const qc = useQueryClient()
  const regionNames = useRegionNames()
  const branchName = useBranchNames()
  const [open, setOpen] = useState(false)
  const [form] = Form.useForm<FormValues>()

  const users = useQuery({ queryKey: ['users'], queryFn: listUsers })
  const regions = useQuery({ queryKey: ['regions'], queryFn: listRegions, enabled: open })
  const branches = useQuery({ queryKey: ['branch-options', undefined], queryFn: () => listBranches({ limit: 100, skip: 0 }), enabled: open })

  const create = useMutation({
    mutationFn: createUser,
    onSuccess: () => {
      message.success('Пользователь создан')
      qc.invalidateQueries({ queryKey: ['users'] })
      form.resetFields()
      setOpen(false)
    },
  })
  const toggle = useMutation({
    mutationFn: ({ id, active }: { id: number; active: boolean }) => setUserActive(id, active),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
    onError: (e) => message.error(errorMessage(e)),
  })

  if (users.isError) return <div className="page-narrow"><PageHeader title="Пользователи" /><ErrorBlock error={users.error} onRetry={() => users.refetch()} /></div>

  return (
    <div className="page-narrow">
      <PageHeader
        title="Пользователи"
        subtitle="Учётные записи и роли"
        extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>Добавить пользователя</Button>}
      />
      <Table<User>
        rowKey="id"
        loading={users.isLoading}
        dataSource={users.data ?? []}
        scroll={{ x: 800 }}
        pagination={{ pageSize: 15, showTotal: (t) => `Всего: ${t}` }}
        locale={{ emptyText: <EmptyBlock text="Пользователей нет" /> }}
        columns={[
          { title: 'Email', dataIndex: 'email' },
          { title: 'Роль', dataIndex: 'role', render: (r: Role) => <Tag color="blue">{ROLE_LABELS[r] ?? r}</Tag> },
          { title: 'Регион', dataIndex: 'region_id', render: (id?: number | null) => (id != null ? regionNames[id] ?? `№${id}` : NO_DATA) },
          { title: 'Отделение', dataIndex: 'branch_id', render: (id?: number | null) => (id != null ? branchName(id) : NO_DATA) },
          {
            title: 'Активен',
            dataIndex: 'is_active',
            render: (v: boolean | undefined, u) => (
              <Switch
                checked={v !== false}
                disabled={u.id === me?.id}
                aria-label={`Активность пользователя ${u.email}`}
                loading={toggle.isPending && toggle.variables?.id === u.id}
                onChange={(active) => toggle.mutate({ id: u.id, active })}
              />
            ),
          },
        ]}
      />

      <Modal
        open={open}
        title="Новый пользователь"
        okText="Создать"
        cancelText="Отмена"
        confirmLoading={create.isPending}
        onOk={() => form.submit()}
        onCancel={() => { form.resetFields(); create.reset(); setOpen(false) }}
        destroyOnClose
        centered
      >
        <Form form={form} layout="vertical" requiredMark={false} onFinish={(v) => create.mutate(v)}>
          {create.isError && <Alert type="error" showIcon style={{ marginBottom: 16 }} message={errorMessage(create.error)} />}
          <Form.Item label="Email" name="email" rules={[{ required: true, message: 'Введите email' }, { type: 'email', message: 'Некорректный email' }]}>
            <Input autoComplete="off" />
          </Form.Item>
          <Form.Item label="Пароль" name="password" rules={[{ required: true, message: 'Введите пароль' }, { min: 8, message: 'Не короче 8 символов' }]}>
            <Input.Password autoComplete="new-password" />
          </Form.Item>
          <Form.Item label="Роль" name="role" rules={[{ required: true, message: 'Выберите роль' }]}>
            <Select options={ALL_ROLES.map((r) => ({ value: r, label: ROLE_LABELS[r] }))} />
          </Form.Item>
          <Form.Item label="Регион" name="region_id" extra="Нужен региональному менеджеру и ролям отделения">
            <Select allowClear options={(regions.data ?? []).map((r) => ({ value: r.id, label: r.name }))} />
          </Form.Item>
          <Form.Item label="Отделение" name="branch_id" extra="Нужно руководителю, сотруднику и эксплуатации">
            <Select allowClear showSearch optionFilterProp="label" options={(branches.data?.items ?? []).map((b) => ({ value: b.id, label: b.name }))} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
