import { http } from './client'
import { isMock } from '@/config'
import { delay } from './mock'
import { mockListWorks, mockOverdueSummary } from './mockMaintenance'
import type { Paginated, Work, WorkQuery } from './types'

export async function listWorks(q: WorkQuery): Promise<Paginated<Work>> {
  if (isMock('maintenance')) {
    await delay()
    return mockListWorks(q)
  }
  const { data } = await http.get<Paginated<Work>>('/maintenance', { params: { ...q, limit: Math.min(q.limit, 200) } })
  return data
}

/** Сводка просрочек: GET /maintenance/overdue?days=7. Нужны только счётчики. */
export async function getOverdueSummary(branchId?: number): Promise<{ overdue_count: number; upcoming_count: number }> {
  if (isMock('maintenance')) {
    await delay(150)
    return mockOverdueSummary(branchId)
  }
  const { data } = await http.get<{ overdue_count: number; upcoming_count: number }>('/maintenance/overdue', { params: { days: 7, branch_id: branchId } })
  return data
}
