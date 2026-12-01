import { useState } from 'react'
import { Link } from 'react-router-dom'
import { DatePicker, Flex, Select, Table, Tag } from 'antd'
import { useQuery } from '@tanstack/react-query'
import type { Dayjs } from 'dayjs'
import { listWorks } from '@/api/maintenance'
import type { Work, WorkStatus } from '@/api/types'
import { ErrorBlock, EmptyBlock } from '@/components/QueryState'
import { useBranchNames } from '@/features/analytics/common'
import { formatDate, NO_DATA } from '@/utils/format'

const STATUS: Record<WorkStatus, { text: string; color?: string }> = {
  planned: { text: 'Запланирована', color: 'blue' },
  in_progress: { text: 'В работе', color: 'gold' },
  done: { text: 'Выполнена', color: 'green' },
  cancelled: { text: 'Отменена' },
}

/** Список работ: вкладка «Работы» в карточке отделения (GET /api/maintenance). */
export function WorksPanel({ branchId }: { branchId?: number }) {
  const [status, setStatus] = useState<WorkStatus | undefined>()
  const [range, setRange] = useState<[Dayjs, Dayjs] | null>(null)
  const [page, setPage] = useState({ current: 1, pageSize: 10 })
  const branchName = useBranchNames()

  const query = useQuery({
    queryKey: ['works', branchId, status, range?.[0]?.format('YYYY-MM-DD'), range?.[1]?.format('YYYY-MM-DD'), page],
    queryFn: () =>
      listWorks({
        skip: (page.current - 1) * page.pageSize,
        limit: page.pageSize,
        branch_id: branchId,
        status,
        date_from: range?.[0].format('YYYY-MM-DD'),
        date_to: range?.[1].format('YYYY-MM-DD'),
      }),
    placeholderData: (prev) => prev,
  })

  return (
    <>
      <Flex gap={12} wrap style={{ marginBottom: 16 }}>
        <Select
          aria-label="Статус работы"
          placeholder="Любой статус"
          allowClear
          style={{ width: 200 }}
          options={(Object.keys(STATUS) as WorkStatus[]).map((k) => ({ value: k, label: STATUS[k].text }))}
          onChange={(v) => { setStatus(v); setPage((p) => ({ ...p, current: 1 })) }}
        />
        <DatePicker.RangePicker
          aria-label="Плановый срок"
          format="DD.MM.YYYY"
          onChange={(v) => { setRange(v?.[0] && v[1] ? [v[0], v[1]] : null); setPage((p) => ({ ...p, current: 1 })) }}
        />
      </Flex>
      {query.isError ? (
        <ErrorBlock error={query.error} onRetry={() => query.refetch()} />
      ) : (
        <Table<Work>
          rowKey="id"
          loading={query.isFetching}
          dataSource={query.data?.items ?? []}
          scroll={{ x: 800 }}
          locale={{ emptyText: <EmptyBlock text="Работ по выбранным условиям нет" /> }}
          pagination={{
            current: page.current,
            pageSize: page.pageSize,
            total: query.data?.total ?? 0,
            showSizeChanger: true,
            showTotal: (t) => `Всего: ${t}`,
            onChange: (current, pageSize) => setPage({ current, pageSize }),
          }}
          columns={[
            { title: 'Плановый срок', dataIndex: 'planned_date', width: 140, render: (v: string) => formatDate(v) },
            { title: 'Вид работ', dataIndex: 'work_type_name' },
            { title: 'Оборудование', dataIndex: 'equipment_name', render: (v: string | null) => v ?? NO_DATA },
            ...(branchId ? [] : [{ title: 'Отделение', dataIndex: 'branch_id', render: (id: number, w: Work) => <Link to={`/branches/${id}`}>{w.branch_name ?? branchName(id)}</Link> }]),
            {
              title: 'Статус',
              dataIndex: 'status',
              render: (v: WorkStatus, w: Work) => (
                <Flex gap={4} wrap>
                  <Tag color={STATUS[v].color} style={{ margin: 0 }}>{STATUS[v].text}</Tag>
                  {w.is_overdue && <Tag color="red" style={{ margin: 0 }}>Просрочена</Tag>}
                </Flex>
              ),
            },
          ]}
        />
      )}
    </>
  )
}
