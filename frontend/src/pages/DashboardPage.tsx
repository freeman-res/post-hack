import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, Card, Col, Flex, List, Row, Statistic, Tag } from 'antd'
import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getAnomalies, getConsumptionAnalytics, getOverview } from '@/api/analytics'
import { useScope } from '@/auth/ScopeContext'
import { PageHeader } from '@/components/PageHeader'
import { ErrorBlock, LoadingBlock, QueryState } from '@/components/QueryState'
import { AnalyticsFilters } from '@/features/analytics/AnalyticsFilters'
import { buildQuery, defaultFilters, formatMonth, useResourceName } from '@/features/analytics/common'
import { CHART_COLORS } from '@/theme'
import { formatNumber, formatRub, formatSignedPercent, toNumber } from '@/utils/format'

export default function DashboardPage() {
  const { regionId, branchId } = useScope()
  const [filters, setFilters] = useState(defaultFilters)
  const query = useMemo(() => buildQuery(filters, { regionId, branchId }), [filters, regionId, branchId])
  const resourceName = useResourceName()

  const overview = useQuery({ queryKey: ['overview', query], queryFn: () => getOverview(query) })
  const consumption = useQuery({ queryKey: ['an-consumption', query], queryFn: () => getConsumptionAnalytics(query) })
  const anomalies = useQuery({ queryKey: ['an-anomalies', query, false], queryFn: () => getAnomalies(query) })

  // Для графиков суммируем только рубли; единицы разных ресурсов не складываем.
  const charts = useMemo(() => {
    const rows = consumption.data?.items ?? []
    const byMonth = new Map<string, number>()
    const byResource = new Map<number, number>()
    let withoutCost = 0
    for (const r of rows) {
      const cost = toNumber(r.cost_rub)
      if (cost == null) { withoutCost++; continue }
      byMonth.set(r.period_start, (byMonth.get(r.period_start) ?? 0) + cost)
      byResource.set(r.resource_type_id, (byResource.get(r.resource_type_id) ?? 0) + cost)
    }
    return {
      withoutCost,
      month: [...byMonth.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([p, cost]) => ({ period: formatMonth(p), cost })),
      resource: [...byResource.entries()].map(([id, cost]) => ({ name: resourceName(id), cost })),
    }
  }, [consumption.data, resourceName])

  const problems = useMemo(() => {
    const seen = new Set<string>()
    return [...(anomalies.data?.items ?? [])]
      .sort((a, b) => (toNumber(b.deviation_pct) ?? 0) - (toNumber(a.deviation_pct) ?? 0))
      .filter((a) => {
        const key = `${a.branch_id}-${a.resource_type_id}`
        if (seen.has(key)) return false
        seen.add(key)
        return true
      })
      .slice(0, 5)
  }, [anomalies.data])

  return (
    <div className="page-narrow">
      <PageHeader title="Обзор сети" subtitle="Затраты в рублях. Единицы разных ресурсов не суммируются." />
      <AnalyticsFilters value={filters} onChange={setFilters} />

      <QueryState query={overview}>
        {(o) => (
          <Flex vertical gap={16}>
            <Row gutter={[16, 16]}>
              <Col xs={12} lg={6}><Card><Statistic title="Отделений" value={formatNumber(o.branch_count)} /></Card></Col>
              <Col xs={12} lg={6}><Card><Statistic title="Затраты за период" value={formatRub(o.cost_rub)} /></Card></Col>
              <Col xs={12} lg={6}>
                <Card><Statistic title="Потенциальная экономия" value={formatRub(o.potential_savings_rub)} valueStyle={{ color: '#237804' }} /></Card>
              </Col>
              <Col xs={12} lg={6}>
                <Card><Statistic title="Аномалии / просроченные работы" value={`${formatNumber(o.anomaly_count)} / ${formatNumber(o.overdue_work_count)}`} /></Card>
              </Col>
            </Row>
            {(o.cost_rows_missing > 0 || o.savings_unestimated_count > 0) && (
              <Alert
                type="warning"
                showIcon
                message="Данные неполные"
                description={[
                  o.cost_rows_missing > 0 && `Для ${o.cost_rows_missing} периодов стоимость не определена, в затраты они не вошли.`,
                  o.savings_unestimated_count > 0 && `Для ${o.savings_unestimated_count} рекомендаций экономию оценить нельзя.`,
                ].filter(Boolean).join(' ')}
              />
            )}
          </Flex>
        )}
      </QueryState>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={14}>
          <Card title="Динамика затрат, ₽ по месяцам">
            {consumption.isLoading ? <LoadingBlock /> : consumption.isError ? <ErrorBlock error={consumption.error} onRetry={() => consumption.refetch()} /> : charts.month.length === 0 ? (
              <Alert type="info" showIcon message="Нет данных за выбранный период" />
            ) : (
              <div style={{ height: 280 }}>
                <ResponsiveContainer>
                  <LineChart data={charts.month}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="period" />
                    <YAxis tickFormatter={(v) => `${Math.round(v / 1000)} тыс.`} width={70} />
                    <Tooltip formatter={(v) => formatRub(Number(v))} />
                    <Line type="monotone" dataKey="cost" name="Затраты" stroke={CHART_COLORS[0]} strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
            {charts.withoutCost > 0 && (
              <Alert type="info" showIcon style={{ marginTop: 12 }} message={`Для ${charts.withoutCost} строк стоимость не определена, на графике они не учтены.`} />
            )}
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="Структура затрат по ресурсам, ₽">
            {charts.resource.length === 0 ? (
              <Alert type="info" showIcon message="Нет данных за выбранный период" />
            ) : (
              <div style={{ height: 280 }}>
                <ResponsiveContainer>
                  <BarChart layout="vertical" data={charts.resource}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" tickFormatter={(v) => `${Math.round(v / 1000)} тыс.`} />
                    <YAxis type="category" dataKey="name" width={110} />
                    <Tooltip formatter={(v) => formatRub(Number(v))} />
                    <Bar dataKey="cost" name="Затраты" fill={CHART_COLORS[0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>
        </Col>
      </Row>

      <Card title="Проблемные отделения" style={{ marginTop: 16 }}>
        {anomalies.isLoading ? <LoadingBlock /> : anomalies.isError ? <ErrorBlock error={anomalies.error} onRetry={() => anomalies.refetch()} /> : (
          <List
            dataSource={problems}
            locale={{ emptyText: 'Отклонений за выбранный период нет' }}
            renderItem={(a) => (
              <List.Item extra={<Tag color="red">{formatSignedPercent(a.deviation_pct)} к ожидаемому</Tag>}>
                <List.Item.Meta
                  title={<Link to={`/branches/${a.branch_id}`}>{a.branch_name}</Link>}
                  description={`${resourceName(a.resource_type_id)}, ${formatMonth(a.period_start)}`}
                />
              </List.Item>
            )}
          />
        )}
      </Card>
    </div>
  )
}
