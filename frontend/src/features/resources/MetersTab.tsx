import { useState } from 'react'
import { Button, Flex, Table, Tag } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { listMeters } from '@/api/resources'
import type { Meter } from '@/api/types'
import { useAuth } from '@/auth/AuthContext'
import { canAddMeter, canAddReading } from '@/auth/permissions'
import { ErrorBlock, EmptyBlock } from '@/components/QueryState'
import { useResourceTypes } from '@/features/analytics/common'
import { formatDate, formatNumber, NO_DATA } from '@/utils/format'
import { MeterModal } from './MeterModal'
import { ReadingModal } from './ReadingModal'

export function MetersTab({ branchId }: { branchId: number }) {
  const { user } = useAuth()
  const [readingFor, setReadingFor] = useState<Meter | null>(null)
  const [addOpen, setAddOpen] = useState(false)
  const types = useResourceTypes()
  const typeOf = (id: number) => types.data?.find((t) => t.id === id)
  const query = useQuery({ queryKey: ['meters', branchId], queryFn: () => listMeters(branchId) })

  if (query.isError) return <ErrorBlock error={query.error} onRetry={() => query.refetch()} />

  return (
    <>
      {canAddMeter(user?.role) && (
        <Flex justify="flex-end" style={{ marginBottom: 12 }}>
          <Button icon={<PlusOutlined />} onClick={() => setAddOpen(true)}>Добавить счётчик</Button>
        </Flex>
      )}
      <Table<Meter>
        rowKey="id"
        loading={query.isLoading}
        dataSource={query.data?.items ?? []}
        pagination={false}
        scroll={{ x: 760 }}
        locale={{ emptyText: <EmptyBlock text="У отделения пока нет счётчиков" /> }}
        columns={[
          { title: 'Ресурс', dataIndex: 'resource_type_id', render: (id: number) => typeOf(id)?.name ?? `Ресурс №${id}` },
          { title: 'Серийный номер', dataIndex: 'serial_number', render: (v?: string | null) => v || 'не указан' },
          { title: 'Ед. изм.', dataIndex: 'resource_type_id', key: 'unit', width: 90, render: (id: number) => typeOf(id)?.unit || NO_DATA },
          {
            title: 'Последнее показание',
            align: 'right',
            render: (_: unknown, m) =>
              m.last_reading ? `${formatNumber(m.last_reading.value, typeOf(m.resource_type_id)?.unit)} (${formatDate(m.last_reading.date)})` : NO_DATA,
          },
          {
            title: 'Поверка до',
            dataIndex: 'next_verification_date',
            render: (v?: string | null) =>
              !v ? NO_DATA : dayjs(v).isBefore(dayjs(), 'day') ? <Tag color="red">Просрочена: {formatDate(v)}</Tag> : formatDate(v),
          },
          {
            title: '',
            width: 190,
            render: (_: unknown, m) => canAddReading(user?.role) && <Button type="primary" onClick={() => setReadingFor(m)}>Внести показание</Button>,
          },
        ]}
      />
      <ReadingModal meter={readingFor} onClose={() => setReadingFor(null)} />
      <MeterModal branchId={branchId} open={addOpen} onClose={() => setAddOpen(false)} />
    </>
  )
}
