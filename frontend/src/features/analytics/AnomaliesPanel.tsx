import { useState } from 'react'
import { Alert, Flex, Switch, Table, Tag } from 'antd'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getAnomalies } from '@/api/analytics'
import type { AnalyticsQuery, AnomalyRow, AnomalyStatus } from '@/api/types'
import { EmptyBlock, QueryState } from '@/components/QueryState'
import { formatNumber, formatSignedPercent, toNumber } from '@/utils/format'
import { cmpNum, formatMonth, METHOD_LABEL, useResourceName } from './common'

const STATUS: Record<AnomalyStatus, { text: string; color?: string }> = {
  alert: { text: 'Отклонение', color: 'red' },
  normal: { text: 'Норма', color: 'green' },
  insufficient_data: { text: 'Недостаточно данных' },
}

export function AnomaliesPanel({ query }: { query: AnalyticsQuery }) {
  const [includeAll, setIncludeAll] = useState(false)
  const q = useQuery({ queryKey: ['an-anomalies', query, includeAll], queryFn: () => getAnomalies(query, includeAll) })
  const resourceName = useResourceName()

  return (
    <>
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message={`Отклонением считается превышение ожидаемого уровня на ${query.threshold_pct ?? 30} % и более. Уровень берётся из истории отделения за тот же сезон (не меньше 3 периодов), иначе из сравнения с похожими отделениями.`}
      />
      <Flex align="center" gap={8} style={{ marginBottom: 12 }}>
        <Switch checked={includeAll} onChange={setIncludeAll} aria-label="Показывать все периоды" />
        <span>Показывать и периоды в норме или без данных</span>
      </Flex>
      <QueryState query={q} isEmpty={(d) => d.items.length === 0}>
        {(d) => (
          <Table<AnomalyRow>
            rowKey={(r) => `${r.branch_id}-${r.resource_type_id}-${r.period_start}`}
            dataSource={d.items}
            scroll={{ x: 1150 }}
            pagination={{ pageSize: 12, showTotal: (t) => `Всего: ${t}` }}
            locale={{ emptyText: <EmptyBlock text="Отклонений за выбранный период нет" /> }}
            columns={[
              { title: 'Период', dataIndex: 'period_start', sorter: (a, b) => a.period_start.localeCompare(b.period_start), render: (v: string) => formatMonth(v) },
              { title: 'Отделение', dataIndex: 'branch_name', render: (v: string, r) => <Link to={`/branches/${r.branch_id}`}>{v}</Link> },
              { title: 'Ресурс', dataIndex: 'resource_type_id', render: (id: number) => resourceName(id) },
              {
                title: 'Статус',
                dataIndex: 'status',
                render: (v: AnomalyStatus, r) => (
                  <Flex vertical gap={2}>
                    <Tag color={STATUS[v].color} style={{ width: 'fit-content', margin: 0 }}>{STATUS[v].text}</Tag>
                    {r.attention === 'high' && <span style={{ fontSize: 12 }}>Высокое внимание</span>}
                  </Flex>
                ),
              },
              { title: 'Факт', align: 'right', render: (_: unknown, r) => formatNumber(r.actual, r.unit) },
              { title: 'Ожидалось', align: 'right', render: (_: unknown, r) => formatNumber(r.baseline, r.unit) },
              { title: 'Разница', align: 'right', render: (_: unknown, r) => formatNumber(r.difference, r.unit) },
              {
                title: 'Отклонение',
                align: 'right',
                defaultSortOrder: 'descend',
                sorter: (a, b) => cmpNum(toNumber(a.deviation_pct), toNumber(b.deviation_pct)),
                render: (_: unknown, r) => formatSignedPercent(r.deviation_pct),
              },
              { title: 'Сравнение', dataIndex: 'method', render: (m: AnomalyRow['method']) => (m ? METHOD_LABEL[m] : 'нет данных') },
            ]}
          />
        )}
      </QueryState>
    </>
  )
}
