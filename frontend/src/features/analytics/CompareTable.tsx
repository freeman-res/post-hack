import { Alert, Table, Tag } from 'antd'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getCompare } from '@/api/analytics'
import type { AnalyticsQuery, CompareRow } from '@/api/types'
import { EmptyBlock, QueryState } from '@/components/QueryState'
import { CHART_COLORS } from '@/theme'
import { formatNumber, formatRub, toNumber } from '@/utils/format'
import { cmpNum, useResourceName } from './common'

export function CompareTable({ query }: { query: AnalyticsQuery }) {
  const q = useQuery({ queryKey: ['an-compare', query], queryFn: () => getCompare(query) })
  const resourceName = useResourceName()

  return (
    <QueryState query={q} isEmpty={(d) => d.items.length === 0}>
      {(d) => {
        const chart = query.resource_type_id
          ? d.items
              .filter((r) => toNumber(r.per_m2) != null)
              .map((r) => ({ name: r.branch_name, per_m2: toNumber(r.per_m2) }))
              .sort((a, b) => (b.per_m2 ?? 0) - (a.per_m2 ?? 0))
              .slice(0, 15)
          : []
        const unit = d.items[0]?.unit
        return (
          <>
            {chart.length > 0 && (
              <div style={{ height: Math.max(220, chart.length * 28), marginBottom: 16 }}>
                <ResponsiveContainer>
                  <BarChart layout="vertical" data={chart}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" />
                    <YAxis type="category" dataKey="name" width={110} />
                    <Tooltip formatter={(v) => formatNumber(Number(v), `${unit}/м²`)} />
                    <Bar dataKey="per_m2" name={`Расход на м², ${unit}`} fill={CHART_COLORS[0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
            {!query.resource_type_id && (
              <Alert
                type="info"
                showIcon
                style={{ marginBottom: 16 }}
                message="Выберите ресурс, чтобы увидеть график сравнения: единицы разных ресурсов не сопоставляются."
              />
            )}
            <Table<CompareRow>
              rowKey={(r) => `${r.branch_id}-${r.resource_type_id}`}
              dataSource={d.items}
              scroll={{ x: 900 }}
              pagination={{ pageSize: 15, showTotal: (t) => `Всего: ${t}` }}
              locale={{ emptyText: <EmptyBlock /> }}
              columns={[
                { title: 'Отделение', dataIndex: 'branch_name', sorter: (a, b) => a.branch_name.localeCompare(b.branch_name), render: (v: string, r) => <Link to={`/branches/${r.branch_id}`}>{v}</Link> },
                { title: 'Ресурс', dataIndex: 'resource_type_id', render: (id: number) => resourceName(id) },
                { title: 'Расход', align: 'right', sorter: (a, b) => cmpNum(toNumber(a.consumption), toNumber(b.consumption)), render: (_: unknown, r) => formatNumber(r.consumption, r.unit) },
                { title: 'Стоимость', align: 'right', sorter: (a, b) => cmpNum(toNumber(a.cost_rub), toNumber(b.cost_rub)), render: (_: unknown, r) => formatRub(r.cost_rub) },
                { title: 'На м²', align: 'right', sorter: (a, b) => cmpNum(toNumber(a.per_m2), toNumber(b.per_m2)), render: (_: unknown, r) => formatNumber(r.per_m2, `${r.unit}/м²`) },
                { title: 'На посетителя', align: 'right', render: (_: unknown, r) => formatNumber(r.per_visitor, `${r.unit}/чел.`) },
                {
                  title: 'Данные',
                  render: (_: unknown, r) => (r.complete ? <Tag color="green">Полные</Tag> : <Tag color="orange">Есть пропуски</Tag>),
                },
              ]}
            />
          </>
        )
      }}
    </QueryState>
  )
}
