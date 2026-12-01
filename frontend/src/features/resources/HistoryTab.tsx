import { useMemo, useState } from 'react'
import { Alert } from 'antd'
import { AnalyticsFilters } from '@/features/analytics/AnalyticsFilters'
import { ConsumptionPanel } from '@/features/analytics/ConsumptionPanel'
import { buildQuery, defaultFilters } from '@/features/analytics/common'

export function HistoryTab({ branchId }: { branchId: number }) {
  const [filters, setFilters] = useState(defaultFilters)
  const query = useMemo(() => buildQuery(filters, { branchId }), [filters, branchId])
  return (
    <>
      <AnalyticsFilters value={filters} onChange={setFilters} />
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="Расход месяца это разность соседних показаний, стоимость считается по тарифу. Расчёт выполняет сервер. Если в месяце нет показаний, расход не определён."
      />
      <ConsumptionPanel query={query} />
    </>
  )
}
