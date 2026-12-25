import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import type { Municipality } from '@/types'

interface TerritoryContextValue {
  compared: Municipality[]
  addComparison: (municipality: Municipality) => void
  removeComparison: (ibgeId: string) => void
  clearComparison: () => void
}

const TerritoryContext = createContext<TerritoryContextValue | null>(null)

export function TerritoryProvider({ children }: { children: ReactNode }) {
  const [compared, setCompared] = useState<Municipality[]>([])
  const addComparison = useCallback((municipality: Municipality) => {
    setCompared((current) => current.some((item) => item.ibge_id === municipality.ibge_id)
      ? current
      : current.length >= 4 ? current : [...current, municipality])
  }, [])
  const removeComparison = useCallback((ibgeId: string) => {
    setCompared((current) => current.filter((item) => item.ibge_id !== ibgeId))
  }, [])
  const clearComparison = useCallback(() => setCompared([]), [])
  const value = useMemo(() => ({ compared, addComparison, removeComparison, clearComparison }), [compared, addComparison, removeComparison, clearComparison])
  return <TerritoryContext.Provider value={value}>{children}</TerritoryContext.Provider>
}

export function useTerritory() {
  const context = useContext(TerritoryContext)
  if (!context) throw new Error('useTerritory deve ser usado dentro de TerritoryProvider')
  return context
}
