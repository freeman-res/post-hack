import { useState } from 'react'
import { Button, Checkbox, DatePicker, Drawer, Flex, Form, Input, Modal, Select, Table, Tag, Timeline } from 'antd'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { http } from '@/api/client'
import { confirmAction } from '@/components/confirm'
import { PageHeader } from '@/components/PageHeader'
import { EmptyBlock, ErrorBlock, QueryState } from '@/components/QueryState'
import { formatDate } from '@/utils/format'
import {
  type Equipment, EQUIPMENT_STATUS, type EquipmentStatus, type HistoryRow, LiveOnly, named, TASK_STATUS,
  toOptions, useAction, useBranches, useDict, useRights,
} from '../common'

const DATES = ['install_date', 'next_maintenance_date'] as const

function EquipmentForm({ item, branchId, open, onClose }: { item?: Equipment; branchId?: number; open: boolean; onClose: () => void }) {
  const [form] = Form.useForm()
  const rights = useRights()
  const branches = useBranches()
  const types = useDict('equipment_types')
  const statusOnly = rights.isTechnician
  const initial = item
    ? {
        ...item,
        install_date: item.install_date ? dayjs(item.install_date) : null,
        next_maintenance_date: item.next_maintenance_date ? dayjs(item.next_maintenance_date) : null,
      }
    : { status: 'active', branch_id: branchId }

  const save = useAction(async (values: Record<string, unknown>) => {
    const body: Record<string, unknown> = {}
    for (const [key, raw] of Object.entries(values)) {
      const value = dayjs.isDayjs(raw) ? raw.format('YYYY-MM-DD') : raw === undefined || raw === '' ? null : raw
      if (!item) {
        if (value !== null) body[key] = value
      } else if (key !== 'branch_id' && value !== ((item as unknown as Record<string, unknown>)[key] ?? null)) {
        body[key] = value
      }
    }
    return item ? http.patch(`/equipment/${item.id}`, body) : http.post('/equipment', body)
  }, onClose)

  return (
    <Modal open={open} title={item ? item.name : 'Новое оборудование'} okText="Сохранить" cancelText="Отмена" destroyOnClose
      confirmLoading={save.isPending} onCancel={onClose}
      onOk={() => form.validateFields().then((v) => save.mutate(v))}>
      <Form key={item?.id ?? 'new'} form={form} layout="vertical" initialValues={initial} preserve={false}>
        <Form.Item name="branch_id" label="Отделение" rules={[{ required: true, message: 'Выберите отделение' }]}>
          <Select showSearch optionFilterProp="label" disabled={!!item} options={named(branches.data)} />
        </Form.Item>
        <Form.Item name="equipment_type_id" label="Тип" rules={[{ required: true, message: 'Выберите тип' }]}>
          <Select disabled={statusOnly} options={named(types.data)} />
        </Form.Item>
        <Form.Item name="name" label="Наименование" rules={[{ required: true, whitespace: true, message: 'Введите наименование' }]}>
          <Input maxLength={200} disabled={statusOnly} />
        </Form.Item>
        <Form.Item name="inventory_number" label="Инвентарный номер">
          <Input maxLength={100} disabled={statusOnly} />
        </Form.Item>
        <Form.Item name="status" label="Состояние" rules={[{ required: true }]}>
          <Select options={toOptions(EQUIPMENT_STATUS)} />
        </Form.Item>
        {DATES.map((name) => (
          <Form.Item key={name} name={name} label={name === 'install_date' ? 'Дата установки' : 'Следующее обслуживание'}>
            <DatePicker format="DD.MM.YYYY" style={{ width: '100%' }} disabled={statusOnly} />
          </Form.Item>
        ))}
        <Form.Item name="responsible_person" label="Ответственное лицо">
          <Input maxLength={150} disabled={statusOnly} />
        </Form.Item>
      </Form>
    </Modal>
  )
}

/** Реестр оборудования. С branchId можно вставить во вкладку карточки отделения. */
export function EquipmentTable({ branchId }: { branchId?: number }) {
  const rights = useRights()
  const branches = useBranches()
  const types = useDict('equipment_types')
  const [filters, setFilters] = useState<{ branch_id?: number; equipment_type_id?: number; status?: EquipmentStatus; is_archived?: boolean }>({})
  const [page, setPage] = useState(1)
  const [editing, setEditing] = useState<Equipment>()
  const [creating, setCreating] = useState(false)
  const [historyOf, setHistoryOf] = useState<Equipment>()
  const params = { ...filters, branch_id: branchId ?? filters.branch_id }
  const set = (patch: typeof filters) => { setFilters((f) => ({ ...f, ...patch })); setPage(1) }

  const query = useQuery({
    queryKey: ['f', 'equipment', params, page],
    queryFn: async () =>
      (await http.get<{ items: Equipment[]; total: number }>('/equipment', { params: { ...params, skip: (page - 1) * 20, limit: 20 } })).data,
  })
  const history = useQuery({
    queryKey: ['f', 'equipment-history', historyOf?.id],
    enabled: !!historyOf,
    queryFn: async () => (await http.get<HistoryRow[]>(`/equipment/${historyOf!.id}/history`)).data,
  })
  const archive = useAction((item: Equipment) => http.patch(`/equipment/${item.id}`, { is_archived: !item.is_archived }))

  return (
    <>
      <Flex gap={12} wrap align="center" style={{ marginBottom: 12 }}>
        {!branchId && (
          <Select aria-label="Отделение" placeholder="Все отделения" allowClear showSearch optionFilterProp="label" style={{ width: 240 }}
            options={named(branches.data)} onChange={(v) => set({ branch_id: v })} />
        )}
        <Select aria-label="Тип" placeholder="Любой тип" allowClear style={{ width: 220 }} options={named(types.data)}
          onChange={(v) => set({ equipment_type_id: v })} />
        <Select aria-label="Состояние" placeholder="Любое состояние" allowClear style={{ width: 180 }}
          options={toOptions(EQUIPMENT_STATUS)} onChange={(v) => set({ status: v })} />
        <Checkbox onChange={(e) => set({ is_archived: e.target.checked })}>Архив</Checkbox>
        <div style={{ flex: 1 }} />
        {rights.canCreate && <Button type="primary" onClick={() => setCreating(true)}>Добавить оборудование</Button>}
      </Flex>
      {query.isError ? (
        <ErrorBlock error={query.error} onRetry={() => query.refetch()} />
      ) : (
        <Table<Equipment>
          rowKey="id" loading={query.isFetching} dataSource={query.data?.items ?? []} scroll={{ x: 1000 }}
          locale={{ emptyText: <EmptyBlock text="Оборудование не найдено" /> }}
          pagination={{ current: page, pageSize: 20, total: query.data?.total ?? 0, onChange: setPage, showSizeChanger: false, showTotal: (n) => `Всего: ${n}` }}
          columns={[
            { title: 'Наименование', dataIndex: 'name' },
            { title: 'Тип', dataIndex: 'equipment_type_name' },
            ...(branchId ? [] : [{ title: 'Отделение', dataIndex: 'branch_id', render: (v: number) => branches.data?.find((b) => b.id === v)?.name ?? `№${v}` }]),
            { title: 'Инв. номер', dataIndex: 'inventory_number', render: (v: string | null) => v ?? '—' },
            { title: 'Состояние', dataIndex: 'status', render: (v: EquipmentStatus) => <Tag color={EQUIPMENT_STATUS[v].color}>{EQUIPMENT_STATUS[v].label}</Tag> },
            { title: 'След. обслуживание', dataIndex: 'next_maintenance_date', render: (v: string | null) => (v ? formatDate(v) : '—') },
            {
              title: 'Действия', key: 'actions',
              render: (_: unknown, item: Equipment) => (
                <Flex gap={4} wrap>
                  <Button size="small" onClick={() => setHistoryOf(item)}>История</Button>
                  {(rights.canEdit || rights.isTechnician) && !item.is_archived && (
                    <Button size="small" onClick={() => setEditing(item)}>Изменить</Button>
                  )}
                  {rights.canEdit && (
                    <Button size="small" danger={!item.is_archived}
                      onClick={() => confirmAction({
                        title: item.is_archived ? 'Вернуть из архива?' : 'Убрать в архив?',
                        content: 'История работ сохраняется.',
                        onOk: () => archive.mutateAsync(item),
                      })}>
                      {item.is_archived ? 'Вернуть' : 'В архив'}
                    </Button>
                  )}
                </Flex>
              ),
            },
          ]}
        />
      )}
      <EquipmentForm open={creating || !!editing} item={editing} branchId={params.branch_id}
        onClose={() => { setCreating(false); setEditing(undefined) }} />
      <Drawer open={!!historyOf} onClose={() => setHistoryOf(undefined)} title={`История работ: ${historyOf?.name ?? ''}`} width={Math.min(480, window.innerWidth)}>
        <QueryState query={history}>
          {(rows) => rows.length === 0 ? <EmptyBlock text="Работ по этому оборудованию не было" /> : (
            <Timeline items={rows.map((h) => ({
              children: <>Работа №{h.task_id}: <b>{TASK_STATUS[h.new_status].label}</b>, {new Date(h.changed_at).toLocaleString('ru-RU')}{h.comment && <div>{h.comment}</div>}</>,
            }))} />
          )}
        </QueryState>
      </Drawer>
    </>
  )
}

export default function EquipmentPage() {
  return (
    <div className="page-narrow">
      <PageHeader title="Оборудование" subtitle="Реестр оборудования отделений" />
      <LiveOnly><EquipmentTable /></LiveOnly>
    </div>
  )
}
