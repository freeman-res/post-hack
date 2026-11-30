import { useMemo, useState } from 'react'
import { Flex, Typography } from 'antd'
import { AnalyticsFilters } from './AnalyticsFilters'
import { AnomaliesPanel } from './AnomaliesPanel'
import { ConsumptionPanel } from './ConsumptionPanel'
import { RecommendationsPanel } from './RecommendationsPanel'
import { buildQuery, defaultFilters } from './common'

/** Вкладка «Аналитика» в карточке отделения. */
export function BranchAnalytics({ branchId }: { branchId: number }) {
  const [filters, setFilters] = useState(defaultFilters)
  const query = useMemo(() => buildQuery(filters, { branchId }), [filters, branchId])
  return (
    <Flex vertical gap={8}>
      <AnalyticsFilters value={filters} onChange={setFilters} showThreshold />
      <Typography.Title level={5}>Потребление</Typography.Title>
      <ConsumptionPanel query={query} />
      <Typography.Title level={5} style={{ marginTop: 16 }}>Аномалии</Typography.Title>
      <AnomaliesPanel query={query} />
    </Flex>
  )
}

/** Вкладка «Рекомендации» в карточке отделения. */
export function BranchRecommendations({ branchId }: { branchId: number }) {
  const [filters, setFilters] = useState(defaultFilters)
  const query = useMemo(() => buildQuery(filters, { branchId }), [filters, branchId])
  return (
    <>
      <AnalyticsFilters value={filters} onChange={setFilters} showThreshold />
      <RecommendationsPanel query={query} />
    </>
  )
}
