import { useMemo, useState } from 'react'
import { Card, Statistic } from 'antd'
import { useQuery } from '@tanstack/react-query'
import { getOverview } from '@/api/analytics'
import { useScope } from '@/auth/ScopeContext'
import { PageHeader } from '@/components/PageHeader'
import { AnalyticsFilters } from '@/features/analytics/AnalyticsFilters'
import { RecommendationsPanel } from '@/features/analytics/RecommendationsPanel'
import { buildQuery, defaultFilters } from '@/features/analytics/common'
import { formatRub } from '@/utils/format'

export default function RecommendationsPage() {
  const { regionId, branchId } = useScope()
  const [filters, setFilters] = useState(defaultFilters)
  const query = useMemo(() => buildQuery(filters, { regionId, branchId }), [filters, regionId, branchId])
  const overview = useQuery({ queryKey: ['overview', query], queryFn: () => getOverview(query) })

  return (
    <div className="page-narrow">
      <PageHeader title="Рекомендации" subtitle="Что проверить и сколько можно сэкономить" />
      <AnalyticsFilters value={filters} onChange={setFilters} showThreshold />
      <Card style={{ marginBottom: 16 }} loading={overview.isLoading}>
        <Statistic
          title="Потенциальная экономия по всем рекомендациям"
          value={overview.isError ? 'нет данных' : formatRub(overview.data?.potential_savings_rub)}
          valueStyle={{ color: '#237804' }}
        />
      </Card>
      <RecommendationsPanel query={query} />
    </div>
  )
}
