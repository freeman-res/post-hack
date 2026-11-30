import { useMemo, useState } from 'react'
import { Tabs } from 'antd'
import { useScope } from '@/auth/ScopeContext'
import { PageHeader } from '@/components/PageHeader'
import { AnalyticsFilters } from '@/features/analytics/AnalyticsFilters'
import { AnomaliesPanel } from '@/features/analytics/AnomaliesPanel'
import { CompareTable } from '@/features/analytics/CompareTable'
import { ConsumptionPanel } from '@/features/analytics/ConsumptionPanel'
import { buildQuery, defaultFilters } from '@/features/analytics/common'

export default function AnalyticsPage() {
  const { regionId, branchId } = useScope()
  const [filters, setFilters] = useState(defaultFilters)
  const query = useMemo(() => buildQuery(filters, { regionId, branchId }), [filters, regionId, branchId])

  return (
    <div className="page-narrow">
      <PageHeader title="Аналитика" subtitle="Сравнение отделений и периодов, аномалии потребления" />
      <AnalyticsFilters value={filters} onChange={setFilters} showThreshold />
      <Tabs
        destroyInactiveTabPane
        items={[
          { key: 'compare', label: 'Сравнение отделений', children: <CompareTable query={query} /> },
          { key: 'consumption', label: 'Потребление по месяцам', children: <ConsumptionPanel query={query} /> },
          { key: 'anomalies', label: 'Аномалии', children: <AnomaliesPanel query={query} /> },
        ]}
      />
    </div>
  )
}
