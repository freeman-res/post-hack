import { Alert, Button, Card, Descriptions, Flex, Tag, Typography } from 'antd'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getRecommendations } from '@/api/analytics'
import type { AnalyticsQuery } from '@/api/types'
import { QueryState } from '@/components/QueryState'
import { formatNumber, formatRub, toNumber } from '@/utils/format'
import { formatMonth, METHOD_LABEL, useBranchNames, useResourceName } from './common'

export function RecommendationsPanel({ query }: { query: AnalyticsQuery }) {
  const q = useQuery({ queryKey: ['an-recs', query], queryFn: () => getRecommendations(query) })
  const resourceName = useResourceName()
  const branchName = useBranchNames()

  return (
    <QueryState query={q} isEmpty={(d) => d.items.length === 0}>
      {(d) => {
        const items = [...d.items].sort((a, b) => (toNumber(b.potential_savings_rub) ?? -1) - (toNumber(a.potential_savings_rub) ?? -1))
        return (
          <Flex vertical gap={16}>
            {items.map((r) => {
              const works = r.basis.related_open_work_ids.length
              return (
                <Card
                  key={`${r.branch_id}-${r.resource_type_id}-${r.period_start}`}
                  title={
                    <Flex gap={8} wrap align="center">
                      <Link to={`/branches/${r.branch_id}`}>{branchName(r.branch_id)}</Link>
                      <Tag color="blue">{resourceName(r.resource_type_id)}</Tag>
                      <Tag>{formatMonth(r.period_start)}</Tag>
                    </Flex>
                  }
                  extra={
                    toNumber(r.potential_savings_rub) == null ? (
                      <Tag>экономию оценить нельзя</Tag>
                    ) : (
                      <Typography.Text strong style={{ color: '#237804' }}>Потенциал: {formatRub(r.potential_savings_rub)}</Typography.Text>
                    )
                  }
                >
                  <Descriptions
                    size="small"
                    column={1}
                    labelStyle={{ width: 190 }}
                    items={[
                      { key: 'problem', label: 'Проблема', children: `Расход ${formatNumber(r.basis.actual, r.basis.unit)} при ожидаемом ${formatNumber(r.basis.target, r.basis.unit)}` },
                      { key: 'cause', label: 'Возможная причина', children: r.possible_cause },
                      { key: 'action', label: 'Что сделать', children: r.action },
                      { key: 'basis', label: 'Основание', children: r.basis.comparison_method ? METHOD_LABEL[r.basis.comparison_method] : 'нет данных' },
                      { key: 'tariff', label: 'Тариф', children: r.tariff_rub_per_unit ? `${formatNumber(r.tariff_rub_per_unit)} ₽ за ${r.basis.unit}` : 'нет данных' },
                      { key: 'works', label: 'Открытые работы', children: works > 0 ? `${works} шт. по отделению` : 'нет' },
                    ]}
                  />
                  <Alert type="warning" showIcon style={{ marginTop: 12 }} message="Допущение" description={r.assumption} />
                  {works > 0 && (
                    <Link to={`/branches/${r.branch_id}`}><Button type="link" style={{ paddingLeft: 0 }}>Открыть отделение</Button></Link>
                  )}
                </Card>
              )
            })}
          </Flex>
        )
      }}
    </QueryState>
  )
}
