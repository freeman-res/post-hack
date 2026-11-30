import { http } from './client'
import { isMock } from '@/config'
import { delay } from './mock'
import { MOCK_RESOURCE_TYPES, mockAnomalies, mockCompare, mockConsumption, mockOverview, mockRecommendations } from './mockAnalytics'
import type { AnalyticsQuery, AnomalyRow, CompareRow, ConsumptionRow, Overview, RecommendationRow, ResourceType } from './types'

type List<T> = { items: T[]; total: number }
const unwrap = <T,>(d: T[] | List<T>): T[] => (Array.isArray(d) ? d : d.items)

export async function getOverview(q: AnalyticsQuery): Promise<Overview> {
  if (isMock('analytics')) { await delay(); return mockOverview(q) }
  const { data } = await http.get<Overview>('/analytics/overview', { params: q })
  return data
}

export async function getConsumptionAnalytics(q: AnalyticsQuery): Promise<List<ConsumptionRow>> {
  if (isMock('analytics')) { await delay(); return mockConsumption(q) }
  const { data } = await http.get<List<ConsumptionRow>>('/analytics/consumption', { params: q })
  return data
}

export async function getCompare(q: AnalyticsQuery): Promise<List<CompareRow>> {
  if (isMock('analytics')) { await delay(); return mockCompare(q) }
  const { data } = await http.get<List<CompareRow>>('/analytics/compare', { params: q })
  return data
}

export async function getAnomalies(q: AnalyticsQuery, includeAll = false): Promise<List<AnomalyRow>> {
  if (isMock('analytics')) { await delay(); return mockAnomalies(q, includeAll) }
  const { data } = await http.get<List<AnomalyRow>>('/analytics/anomalies', { params: { ...q, include_all: includeAll } })
  return data
}

export async function getRecommendations(q: AnalyticsQuery): Promise<List<RecommendationRow>> {
  if (isMock('analytics')) { await delay(); return mockRecommendations(q) }
  const { data } = await http.get<List<RecommendationRow>>('/analytics/recommendations', { params: q })
  return data
}

/** Типы ресурсов: справочник resource_types (id, название, единица). */
export async function listResourceTypes(): Promise<ResourceType[]> {
  // На моках только когда моками работают и аналитика, и ресурсы: иначе id в данных не совпали бы со справочником.
  if (isMock('analytics') && isMock('resources')) { await delay(100); return MOCK_RESOURCE_TYPES }
  const { data } = await http.get<{ id: number; name: string; unit?: string | null }[] | List<{ id: number; name: string; unit?: string | null }>>(
    '/dictionaries/resource_types',
  )
  return unwrap(data).map((d) => ({ id: d.id, name: d.name, unit: d.unit ?? '' }))
}
