import { Alert, Table, Tag, Typography } from 'antd'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getConsumptionAnalytics } from '@/api/analytics'
import type { AnalyticsQuery, ConsumptionRow } from '@/api/types'
import { EmptyBlock, QueryState } from '@/components/QueryState'
import { CHART_COLORS } from '@/theme'
import { formatNumber, formatRub, formatSignedPercent, toNumber } from '@/utils/format'
import { cmpNum, formatMonth, useResourceName } from './common'

export function ConsumptionPanel({ query }: { query: AnalyticsQuery }) {
  const q = useQuery({ queryKey: ['an-consumption', query], queryFn: () => getConsumptionAnalytics(query) })
  const resourceName = useResourceName()

  return (
    <QueryState query={q} isEmpty={(d) => d.items.length === 0}>
      {(d) => {
        const single = !!query.branch_id && !!query.resource_type_id
        const unit = d.items[0]?.unit
        const chart = single
          ? [...d.items]
              .sort((a, b) => a.period_start.localeCompare(b.period_start))
              .map((r) => ({ period: formatMonth(r.period_start), consumption: toNumber(r.consumption) }))
          : []
        const hasMissing = d.items.some((r) => r.quality === 'missing')
        return (
          <>
            {single ? (
              <div style={{ height: 260, marginBottom: 16 }}>
                <ResponsiveContainer>
                  <LineChart data={chart}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="period" />
                    <YAxis width={70} />
                    <Tooltip formatter={(v) => formatNumber(Number(v), unit)} />
                    <Line type="monotone" dataKey="consumption" name={`Расход, ${unit}`} stroke={CHART_COLORS[0]} strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <Typography.Paragraph type="secondary">
                График динамики строится для одного отделения и одного ресурса: выберите их в верхней панели и в фильтре.
              </Typography.Paragraph>
            )}
            {hasMissing && (
              <Alert
                type="warning"
                showIcon
                style={{ marginBottom: 16 }}
                message="В некоторых месяцах нет показаний: расход там не рассчитан. Это отсутствие данных, а не нулевое потребление."
              />
            )}
            <Table<ConsumptionRow>
              rowKey={(r) => `${r.branch_id}-${r.resource_type_id}-${r.period_start}`}
              dataSource={d.items}
              scroll={{ x: 1100 }}
              pagination={{ pageSize: 12, showTotal: (t) => `Всего: ${t}` }}
              locale={{ emptyText: <EmptyBlock /> }}
              columns={[
                { title: 'Период', dataIndex: 'period_start', sorter: (a, b) => a.period_start.localeCompare(b.period_start), render: (v: string) => formatMonth(v) },
                { title: 'Отделение', dataIndex: 'branch_name', render: (v: string, r) => <Link to={`/branches/${r.branch_id}`}>{v}</Link> },
                { title: 'Ресурс', dataIndex: 'resource_type_id', render: (id: number) => resourceName(id) },
                { title: 'Расход', align: 'right', sorter: (a, b) => cmpNum(toNumber(a.consumption), toNumber(b.consumption)), render: (_: unknown, r) => formatNumber(r.consumption, r.unit) },
                { title: 'Стоимость', align: 'right', render: (_: unknown, r) => formatRub(r.cost_rub) },
                { title: 'На м²', align: 'right', render: (_: unknown, r) => formatNumber(r.per_m2, `${r.unit}/м²`) },
                { title: 'На посетителя', align: 'right', render: (_: unknown, r) => formatNumber(r.per_visitor, `${r.unit}/чел.`) },
                { title: 'К пред. месяцу', align: 'right', render: (_: unknown, r) => formatSignedPercent(r.change_previous_pct) },
                { title: 'К прошлому году', align: 'right', render: (_: unknown, r) => formatSignedPercent(r.change_year_pct) },
                { title: 'Данные', dataIndex: 'quality', render: (v: ConsumptionRow['quality']) => (v === 'actual' ? <Tag color="green">Полные</Tag> : <Tag>Нет данных</Tag>) },
              ]}
            />
          </>
        )
      }}
    </QueryState>
  )
}
