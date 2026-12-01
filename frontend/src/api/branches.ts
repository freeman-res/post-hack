import { http } from './client'
import { isMock } from '@/config'
import { delay, MOCK_BRANCHES, MOCK_REGIONS } from './mock'
import type { Branch, BranchQuery, Paginated, Region } from './types'

export async function listRegions(): Promise<Region[]> {
  if (isMock('branches')) {
    await delay(100)
    return MOCK_REGIONS
  }
  const { data } = await http.get<Paginated<Region> | Region[]>('/regions')
  return Array.isArray(data) ? data : data.items
}

export async function listBranches(q: BranchQuery): Promise<Paginated<Branch>> {
  if (isMock('branches')) {
    await delay()
    let rows = MOCK_BRANCHES.filter((b) => {
      if (q.region_id && b.region_id !== q.region_id) return false
      if (b.is_archived) return false // как в backend: архивные в списке не показываются
      if (q.branch_type_id && b.branch_type_id !== q.branch_type_id) return false
      if (q.search) {
        const s = q.search.toLowerCase()
        return [b.name, b.address, b.index].some((v) => v.toLowerCase().includes(s))
      }
      return true
    })
    if (q.sort_by) {
      const key = q.sort_by as keyof Branch
      const dir = q.sort_order === 'desc' ? -1 : 1
      rows = [...rows].sort((a, b) => {
        const x = a[key] ?? ''
        const y = b[key] ?? ''
        return (x > y ? 1 : x < y ? -1 : 0) * dir
      })
    }
    return { items: rows.slice(q.skip, q.skip + Math.min(q.limit, 100)), total: rows.length }
  }
  // limit не больше 100 (ограничение backend)
  const { data } = await http.get<Paginated<Branch>>('/branches', { params: { ...q, limit: Math.min(q.limit, 100) } })
  return data
}
