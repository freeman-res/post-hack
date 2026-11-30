import type { Paginated, Work, WorkQuery, WorkStatus } from './types'

const KINDS = [
  ['cleaning', 'Уборка'],
  ['maintenance', 'Техническое обслуживание'],
  ['meter_verification', 'Поверка счётчиков'],
  ['repair', 'Ремонт'],
] as const
const STATUSES: WorkStatus[] = ['planned', 'in_progress', 'done', 'cancelled', 'planned']
const TODAY = '2026-11-30'

export const MOCK_WORKS: Work[] = Array.from({ length: 48 }, (_, i) => {
  const [kind, name] = KINDS[i % 4]
  const status = STATUSES[i % 5]
  const day = new Date(Date.UTC(2026, 10, 30 + ((i * 5) % 40) - 20))
  const planned = day.toISOString().slice(0, 10)
  return {
    id: 100 + i,
    branch_id: (i % 8) + 1,
    kind,
    work_type_name: name,
    equipment_name: kind === 'cleaning' ? null : kind === 'meter_verification' ? 'Счётчик электроэнергии' : `Оборудование №${(i % 6) + 1}`,
    planned_date: planned,
    status,
    is_overdue: planned < TODAY && (status === 'planned' || status === 'in_progress'),
  }
})

export function mockListWorks(q: WorkQuery): Paginated<Work> {
  const rows = MOCK_WORKS.filter(
    (w) =>
      (!q.branch_id || w.branch_id === q.branch_id) &&
      (!q.status || w.status === q.status) &&
      (!q.date_from || w.planned_date >= q.date_from) &&
      (!q.date_to || w.planned_date <= q.date_to),
  ).sort((a, b) => a.planned_date.localeCompare(b.planned_date))
  return { items: rows.slice(q.skip, q.skip + q.limit), total: rows.length }
}

export const mockOverdueSummary = (branchId?: number) => {
  const rows = MOCK_WORKS.filter((w) => !branchId || w.branch_id === branchId)
  return {
    overdue_count: rows.filter((w) => w.is_overdue).length,
    upcoming_count: rows.filter((w) => !w.is_overdue && (w.status === 'planned' || w.status === 'in_progress') && w.planned_date <= '2026-12-07').length,
  }
}
