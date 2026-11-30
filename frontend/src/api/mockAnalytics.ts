// Мок серверных расчётов аналитики в формате реального backend (числа строками, месячные периоды).
import { MOCK_BRANCHES } from './mock'
import type {
  AnalyticsQuery, AnomalyRow, Branch, CompareRow, ConsumptionRow, Overview, RecommendationRow, ResourceType,
} from './types'

export const MOCK_RESOURCE_TYPES: ResourceType[] = [
  { id: 1, name: 'Электричество', unit: 'кВт·ч' },
  { id: 2, name: 'Тепло', unit: 'Гкал' },
  { id: 3, name: 'Вода', unit: 'м³' },
  { id: 4, name: 'Газ', unit: 'м³' },
]

const TARIFF: Record<number, number> = { 1: 8, 2: 2400, 3: 45, 4: 7 }
const PER_M2: Record<number, number> = { 1: 12, 2: 0.025, 3: 0.25, 4: 0.4 }
const FIRST = '2026-01-01'
const LAST = '2026-11-01'

const pad = (n: number) => String(n).padStart(2, '0')
const str = (n: number, places = 2) => n.toFixed(places)
const monthStart = (y: number, m: number) => `${y}-${pad(m)}-01`
const nextMonth = (ps: string) => {
  const [y, m] = ps.split('-').map(Number)
  return m === 12 ? monthStart(y + 1, 1) : monthStart(y, m + 1)
}
const prevMonth = (ps: string) => {
  const [y, m] = ps.split('-').map(Number)
  return m === 1 ? monthStart(y - 1, 12) : monthStart(y, m - 1)
}

function season(rid: number, month: number): number {
  if (rid === 2) return [11, 12, 1, 2, 3].includes(month) ? 3 : [10, 4].includes(month) ? 1.5 : 0.15
  if (rid === 1) return [12, 1, 2].includes(month) ? 1.2 : 1
  return 1
}

function value(b: Branch, rid: number, ps: string) {
  const m = Number(ps.slice(5, 7))
  const k = b.id * 7 + rid * 3 + m
  const base = (b.area ?? 100) * PER_M2[rid] * season(rid, m) * (1 + (b.id % 5) * 0.06) * (1 + (k % 5) * 0.02)
  const anomaly = k % 23 === 0
  const missing = rid === 3 && (b.id + m) % 11 === 0
  return { base, anomaly, missing, cons: missing ? null : anomaly ? base * 1.5 : base, attendance: 900 + ((b.id * 37 + m * 11) % 400) }
}

function branchesIn(q: AnalyticsQuery): Branch[] {
  return MOCK_BRANCHES.filter(
    (b) =>
      !b.is_archived &&
      (!q.region_id || b.region_id === q.region_id) &&
      (!q.branch_id || b.id === q.branch_id) &&
      (!q.branch_type_id || b.branch_type_id === q.branch_type_id),
  ).slice(0, q.branch_id ? 1 : 15)
}

function monthsIn(q: AnalyticsQuery): string[] {
  const out: string[] = []
  const limit = new Date(q.date_to)
  limit.setDate(limit.getDate() + 1)
  let ps = q.date_from.slice(0, 7) + '-01'
  while (new Date(nextMonth(ps)) <= limit) {
    if (ps >= FIRST && ps <= LAST) out.push(ps)
    ps = nextMonth(ps)
  }
  return out
}

const resourcesIn = (q: AnalyticsQuery) => MOCK_RESOURCE_TYPES.filter((r) => !q.resource_type_id || r.id === q.resource_type_id)

export function mockConsumption(q: AnalyticsQuery): { items: ConsumptionRow[]; total: number } {
  const items: ConsumptionRow[] = []
  for (const ps of monthsIn(q)) {
    for (const b of branchesIn(q)) {
      for (const r of resourcesIn(q)) {
        const v = value(b, r.id, ps)
        const prev = ps > FIRST ? value(b, r.id, prevMonth(ps)) : null
        const area = b.area ?? 100
        items.push({
          branch_id: b.id, branch_name: b.name, region_id: b.region_id, resource_type_id: r.id, unit: r.unit,
          period_start: ps, period_end: nextMonth(ps),
          consumption: v.cons == null ? null : str(v.cons),
          cost_rub: v.cons == null ? null : str(v.cons * TARIFF[r.id]),
          per_m2: v.cons == null ? null : str(v.cons / area, 4),
          per_visitor: v.cons == null ? null : str(v.cons / v.attendance, 4),
          attendance: v.attendance,
          quality: v.missing ? 'missing' : 'actual',
          change_previous_pct: v.cons != null && prev?.cons ? str(((v.cons - prev.cons) / prev.cons) * 100) : null,
          change_year_pct: null, // данные начинаются с 2026 года, прошлого года нет
        })
      }
    }
  }
  return { items, total: items.length }
}

export function mockAnomalies(q: AnalyticsQuery, includeAll = false): { items: AnomalyRow[]; total: number } {
  const threshold = q.threshold_pct ?? 30
  const items: AnomalyRow[] = []
  for (const ps of monthsIn(q)) {
    for (const b of branchesIn(q)) {
      for (const r of resourcesIn(q)) {
        const v = value(b, r.id, ps)
        const status = v.cons == null ? 'insufficient_data' : ((v.cons - v.base) / v.base) * 100 >= threshold ? 'alert' : 'normal'
        if (!includeAll && status !== 'alert') continue
        const dev = v.cons == null ? null : ((v.cons - v.base) / v.base) * 100
        items.push({
          branch_id: b.id, branch_name: b.name, resource_type_id: r.id, unit: r.unit,
          period_start: ps, period_end: nextMonth(ps), status,
          method: v.cons == null ? null : Number(ps.slice(5, 7)) >= 4 ? 'own_seasonal_median' : 'peer_median',
          attention: status === 'alert' ? 'high' : 'none',
          actual: v.cons == null ? null : str(v.cons),
          baseline: v.cons == null ? null : str(v.base),
          difference: v.cons == null ? null : str(v.cons - v.base),
          deviation_pct: dev == null ? null : str(dev),
          peer_baseline_per_m2: null,
          quality: v.missing ? 'missing' : 'actual',
        })
      }
    }
  }
  return { items, total: items.length }
}

export function mockRecommendations(q: AnalyticsQuery): { items: RecommendationRow[]; total: number } {
  const latest = new Map<string, AnomalyRow>()
  for (const a of mockAnomalies(q).items) {
    const key = `${a.branch_id}-${a.resource_type_id}`
    if (!latest.has(key) || a.period_start > latest.get(key)!.period_start) latest.set(key, a)
  }
  const items = [...latest.values()].map((a): RecommendationRow => {
    const excess = Math.max(0, Number(a.actual) - Number(a.baseline))
    return {
      branch_id: a.branch_id, resource_type_id: a.resource_type_id, period_start: a.period_start, period_end: a.period_end,
      possible_cause: 'Повышенное потребление: причину необходимо проверить',
      action: 'Проверить показания, режим работы и оборудование отделения',
      basis: { actual: a.actual, target: a.baseline, unit: a.unit, comparison_method: a.method, related_open_work_ids: a.branch_id % 3 === 0 ? [101, 102] : [] },
      tariff_rub_per_unit: str(TARIFF[a.resource_type_id], 4),
      potential_savings_rub: str(excess * TARIFF[a.resource_type_id]),
      assumption: 'Оценка для указанного периода при достижении уровня сравнения; требуется проверка причины',
    }
  })
  return { items, total: items.length }
}

export function mockOverview(q: AnalyticsQuery): Overview {
  const rows = mockConsumption(q).items
  const costs = rows.filter((r) => r.cost_rub != null).map((r) => Number(r.cost_rub))
  const recs = mockRecommendations(q).items
  const savings = recs.map((r) => Number(r.potential_savings_rub))
  return {
    branch_count: branchesIn(q).length,
    cost_rub: costs.length ? str(costs.reduce((a, c) => a + c, 0)) : null,
    cost_rows_missing: rows.length - costs.length,
    anomaly_count: mockAnomalies(q).total,
    overdue_work_count: Math.min(14, branchesIn(q).length),
    potential_savings_rub: savings.length ? str(savings.reduce((a, c) => a + c, 0)) : null,
    savings_unestimated_count: 0,
  }
}

export function mockCompare(q: AnalyticsQuery): { items: CompareRow[]; total: number } {
  const rows = mockConsumption(q).items
  const groups = new Map<string, ConsumptionRow[]>()
  for (const r of rows) {
    const key = `${r.branch_id}-${r.resource_type_id}`
    groups.set(key, [...(groups.get(key) ?? []), r])
  }
  const items = [...groups.values()].map((g): CompareRow => {
    const complete = g.every((r) => r.consumption != null)
    const b = MOCK_BRANCHES.find((x) => x.id === g[0].branch_id)!
    const total = g.reduce((a, r) => a + Number(r.consumption ?? 0), 0)
    const visitors = g.reduce((a, r) => a + (r.attendance ?? 0), 0)
    return {
      branch_id: g[0].branch_id, branch_name: g[0].branch_name, resource_type_id: g[0].resource_type_id, unit: g[0].unit,
      consumption: complete ? str(total) : null,
      cost_rub: complete ? str(g.reduce((a, r) => a + Number(r.cost_rub ?? 0), 0)) : null,
      per_m2: complete ? str(total / (b.area ?? 100), 4) : null,
      per_visitor: complete ? str(total / visitors, 4) : null,
      periods: g.length, complete,
    }
  })
  return { items, total: items.length }
}

