import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { listRegions } from '@/api/branches'
import { listDictionary } from '@/api/branchDetails'

// Backend отдаёт у отделения только region_id и branch_type_id: названия берём из справочников.
// Запросы кэшируются, поэтому вызывать хуки можно в любом количестве компонентов.
export function useRegionNames(): Record<number, string> {
  const q = useQuery({ queryKey: ['regions'], queryFn: listRegions, staleTime: 5 * 60_000 })
  return useMemo(() => Object.fromEntries((q.data ?? []).map((r) => [r.id, r.name])), [q.data])
}

export function useBranchTypeNames(): Record<number, string> {
  const q = useQuery({ queryKey: ['dict', 'branch_types'], queryFn: () => listDictionary('branch_types'), staleTime: 5 * 60_000 })
  return useMemo(() => Object.fromEntries((q.data ?? []).map((t) => [t.id, t.name])), [q.data])
}
