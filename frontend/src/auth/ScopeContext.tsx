import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'

// Выбор региона и отделения в верхней панели; влияет на дашборд, списки и аналитику.
interface ScopeState {
  regionId?: number
  branchId?: number
  setRegionId: (id?: number) => void
  setBranchId: (id?: number) => void
}

const ScopeContext = createContext<ScopeState | null>(null)

export function ScopeProvider({ children }: { children: ReactNode }) {
  const [regionId, setRegion] = useState<number | undefined>()
  const [branchId, setBranchId] = useState<number | undefined>()
  const value = useMemo<ScopeState>(
    () => ({
      regionId,
      branchId,
      setRegionId: (id) => {
        setRegion(id)
        setBranchId(undefined) // отделение другого региона сбрасываем
      },
      setBranchId,
    }),
    [regionId, branchId],
  )
  return <ScopeContext.Provider value={value}>{children}</ScopeContext.Provider>
}

export function useScope(): ScopeState {
  const ctx = useContext(ScopeContext)
  if (!ctx) throw new Error('useScope должен использоваться внутри ScopeProvider')
  return ctx
}
