import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import dayjs, { type Dayjs } from 'dayjs'
import { listBranches } from '@/api/branches'
import { listResourceTypes } from '@/api/analytics'
import type { AnalyticsQuery, ComparisonMethod } from '@/api/types'

export interface Filters {
  range: [Dayjs, Dayjs] // месяцы: от первого до последнего включительно
  resourceTypeId?: number
  threshold: number // порог отклонения, %
}

export const defaultFilters = (): Filters => ({
  range: [dayjs().subtract(11, 'month').startOf('month'), dayjs().startOf('month')],
  threshold: 30,
})

/** Параметры запроса: период всегда по целым месяцам (аналитика считается помесячно). */
export function buildQuery(f: Filters, scope: { regionId?: number; branchId?: number } = {}): AnalyticsQuery {
  return {
    date_from: f.range[0].startOf('month').format('YYYY-MM-DD'),
    date_to: f.range[1].endOf('month').format('YYYY-MM-DD'),
    region_id: scope.regionId,
    branch_id: scope.branchId,
    resource_type_id: f.resourceTypeId,
    threshold_pct: f.threshold,
  }
}

export const formatMonth = (iso: string) => dayjs(iso).format('MMMM YYYY')

export const METHOD_LABEL: Record<NonNullable<ComparisonMethod>, string> = {
  own_seasonal_median: 'Своя история за тот же сезон',
  peer_median: 'Похожие отделения (тот же регион, тип и режим работы)',
}

export const cmpNum = (a: number | null, b: number | null) => (a ?? -1e15) - (b ?? -1e15)

export function useResourceTypes() {
  return useQuery({ queryKey: ['resource-types'], queryFn: listResourceTypes, staleTime: 5 * 60_000 })
}

/** Название ресурса по id; если справочник недоступен, показываем понятную подпись с номером. */
export function useResourceName(): (id: number) => string {
  const q = useResourceTypes()
  return useMemo(() => (id: number) => q.data?.find((t) => t.id === id)?.name ?? `Ресурс №${id}`, [q.data])
}

/** Названия отделений по id (в рекомендациях backend отдаёт только branch_id). */
export function useBranchNames(): (id: number) => string {
  const q = useQuery({
    queryKey: ['branch-names'],
    queryFn: () => listBranches({ limit: 100, skip: 0 }),
    staleTime: 5 * 60_000,
  })
  return useMemo(() => (id: number) => q.data?.items.find((b) => b.id === id)?.name ?? `Отделение №${id}`, [q.data])
}
