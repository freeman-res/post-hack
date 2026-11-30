import { useState } from 'react'
import { Alert, Button, Calendar, DatePicker, Flex, Select, Table, Tabs, Tag } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useQuery } from '@tanstack/react-query'
import dayjs, { type Dayjs } from 'dayjs'
import { http } from '@/api/client'
import { PageHeader } from '@/components/PageHeader'
import { EmptyBlock, ErrorBlock, QueryState } from '@/components/QueryState'
import { formatDate } from '@/utils/format'
import {
  LiveOnly, named, type Task, TASK_STATUS, type TaskStatus, toOptions, useBranches, useDict, useRights, useUsers,
} from '../common'
import { StatusTags, TaskDrawer } from './TaskDrawer'
import { TaskForm } from './TaskForm'

interface Filters {
  branch_id?: number
  work_type_id?: number
  status?: TaskStatus
  responsible_user_id?: number
}
const FMT = 'YYYY-MM-DD'

function columns(open: (id: number) => void): ColumnsType<Task> {
  return [
    { title: 'Срок', dataIndex: 'planned_date', width: 110, render: (v: string) => formatDate(v) },
    {
      title: 'Работа', dataIndex: 'title',
      render: (v: string, t) => <Button type="link" style={{ padding: 0, whiteSpace: 'normal', textAlign: 'left' }} onClick={() => open(t.id)}>{v}</Button>,
    },
    { title: 'Отделение', dataIndex: 'branch_name' },
    { title: 'Вид', dataIndex: 'work_type_name' },
    { title: 'Статус', key: 'status', width: 230, render: (_, t) => <StatusTags task={t} /> },
  ]
}

function TaskList({ filters, range, open }: { filters: Filters; range: [Dayjs, Dayjs] | null; open: (id: number) => void }) {
  const [page, setPage] = useState(1)
  const params = {
    ...filters,
    date_from: range?.[0].format(FMT),
    date_to: range?.[1].format(FMT),
  }
  const key = JSON.stringify(params)
  const [lastKey, setLastKey] = useState(key)
  if (key !== lastKey) {
    setLastKey(key)
    setPage(1)
  }
  const query = useQuery({
    queryKey: ['f', 'tasks', params, page],
    queryFn: async () =>
      (await http.get<{ items: Task[]; total: number }>('/maintenance', { params: { ...params, skip: (page - 1) * 20, limit: 20 } })).data,
  })
  if (query.isError) return <ErrorBlock error={query.error} onRetry={() => query.refetch()} />
  return (
    <Table<Task>
      rowKey="id" loading={query.isFetching} dataSource={query.data?.items ?? []} columns={columns(open)}
      scroll={{ x: 800 }}
      locale={{ emptyText: <EmptyBlock text="Работ не найдено" /> }}
      pagination={{ current: page, pageSize: 20, total: query.data?.total ?? 0, onChange: setPage, showSizeChanger: false, showTotal: (n) => `Всего: ${n}` }}
    />
  )
}

function TaskCalendar({ filters, open }: { filters: Filters; open: (id: number) => void }) {
  const [month, setMonth] = useState(dayjs())
  const [day, setDay] = useState(dayjs())
  const params = {
    ...filters,
    date_from: month.startOf('month').subtract(7, 'day').format(FMT),
    date_to: month.endOf('month').add(14, 'day').format(FMT),
  }
  const query = useQuery({
    queryKey: ['f', 'calendar', params],
    queryFn: async () => (await http.get<{ items: Task[] }>('/maintenance/calendar', { params })).data.items,
  })
  const byDay = (d: Dayjs) => (query.data ?? []).filter((t) => t.planned_date === d.format(FMT))
  return (
    <Flex vertical gap={12}>
      {query.isError && <ErrorBlock error={query.error} onRetry={() => query.refetch()} />}
      <Calendar
        value={day}
        onSelect={(d) => { setDay(d); setMonth(d) }}
        onPanelChange={(d) => { setDay(d); setMonth(d) }}
        cellRender={(d, info) => {
          if (info.type !== 'date') return null
          const items = byDay(d)
          if (!items.length) return null
          const late = items.filter((t) => t.is_overdue).length
          return (
            <Flex vertical gap={2} align="flex-start">
              <Tag color="blue" style={{ margin: 0 }}>{items.length}</Tag>
              {late > 0 && <Tag color="red" style={{ margin: 0 }}>{late}</Tag>}
            </Flex>
          )
        }}
      />
      <h4 style={{ margin: 0 }}>Работы на {day.format('DD.MM.YYYY')}</h4>
      <Table<Task> rowKey="id" size="small" dataSource={byDay(day)} columns={columns(open)} scroll={{ x: 800 }} pagination={false}
        locale={{ emptyText: <EmptyBlock text="На этот день работ нет" /> }} />
    </Flex>
  )
}

function Reminders({ branchId, open }: { branchId?: number; open: (id: number) => void }) {
  const query = useQuery({
    queryKey: ['f', 'reminders', branchId],
    queryFn: async () =>
      (await http.get<{ overdue: Task[]; upcoming: Task[]; overdue_count: number; upcoming_count: number }>(
        '/maintenance/overdue', { params: { branch_id: branchId, days: 7, limit: 500 } })).data,
  })
  return (
    <QueryState query={query}>
      {(d) => (
        <Flex vertical gap={16}>
          <Alert type={d.overdue_count ? 'error' : 'success'} showIcon
            message={`Просрочено: ${d.overdue_count}. В ближайшие 7 дней: ${d.upcoming_count}.`} />
          <h4 style={{ margin: 0 }}>Просроченные</h4>
          <Table<Task> rowKey="id" dataSource={d.overdue} columns={columns(open)} scroll={{ x: 800 }} pagination={{ pageSize: 10, hideOnSinglePage: true }} />
          <h4 style={{ margin: 0 }}>Предстоящие</h4>
          <Table<Task> rowKey="id" dataSource={d.upcoming} columns={columns(open)} scroll={{ x: 800 }} pagination={{ pageSize: 10, hideOnSinglePage: true }} />
        </Flex>
      )}
    </QueryState>
  )
}

function Content() {
  const rights = useRights()
  const branches = useBranches()
  const workTypes = useDict('work_types')
  const users = useUsers()
  const [filters, setFilters] = useState<Filters>({})
  // по умолчанию ближайшие сроки: полный архив открывается очисткой периода
  const [range, setRange] = useState<[Dayjs, Dayjs] | null>(() => [dayjs().subtract(30, 'day'), dayjs().add(90, 'day')])
  const [tab, setTab] = useState('list')
  const [selected, setSelected] = useState<number>()
  const [creating, setCreating] = useState(false)
  const set = (patch: Filters) => setFilters((f) => ({ ...f, ...patch }))

  return (
    <>
      <PageHeader title="Эксплуатация" subtitle="Уборка, обслуживание, поверка приборов и ремонт"
        extra={rights.canCreate && <Button type="primary" onClick={() => setCreating(true)}>Новая работа</Button>} />
      <Flex gap={12} wrap style={{ marginBottom: 12 }}>
        <Select aria-label="Отделение" placeholder="Все отделения" allowClear showSearch optionFilterProp="label" style={{ width: 240 }}
          options={named(branches.data)} onChange={(v) => set({ branch_id: v })} />
        {tab !== 'reminders' && (
          <>
            <Select aria-label="Вид работы" placeholder="Любой вид" allowClear style={{ width: 200 }}
              options={named(workTypes.data)} onChange={(v) => set({ work_type_id: v })} />
            <Select aria-label="Статус" placeholder="Любой статус" allowClear style={{ width: 170 }}
              options={toOptions(TASK_STATUS)} onChange={(v) => set({ status: v })} />
            {rights.canListUsers && (
              <Select aria-label="Исполнитель" placeholder="Любой исполнитель" allowClear showSearch optionFilterProp="label" style={{ width: 220 }}
                options={(users.data ?? []).map((u) => ({ value: u.id, label: u.email }))}
                onChange={(v) => set({ responsible_user_id: v })} />
            )}
          </>
        )}
        {tab === 'list' && (
          <DatePicker.RangePicker format="DD.MM.YYYY" value={range}
            onChange={(v) => setRange(v?.[0] && v[1] ? [v[0], v[1]] : null)} />
        )}
      </Flex>
      <Tabs activeKey={tab} onChange={setTab} destroyInactiveTabPane items={[
        { key: 'list', label: 'Список', children: <TaskList filters={filters} range={range} open={setSelected} /> },
        { key: 'calendar', label: 'Календарь', children: <TaskCalendar filters={filters} open={setSelected} /> },
        { key: 'reminders', label: 'Просрочки и напоминания', children: <Reminders branchId={filters.branch_id} open={setSelected} /> },
      ]} />
      <TaskDrawer taskId={selected} onClose={() => setSelected(undefined)} />
      <TaskForm open={creating} onClose={() => setCreating(false)} />
    </>
  )
}

export default function MaintenancePage() {
  return <div className="page-narrow"><LiveOnly><Content /></LiveOnly></div>
}
