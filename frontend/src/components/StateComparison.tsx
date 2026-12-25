import { useState } from 'react'
import { MapPinned } from 'lucide-react'
import { DataNotice, ErrorBlock, LoadingBlock } from '@/components/Feedback'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'
import type { State } from '@/types'

type StateSummary = State & { municipality_count: number; indicators_available: number | null; note: string }

export function StateComparison() {
  const states = useAsync(() => api<StateSummary[]>('/territories/states/summary'), [])
  const [first, setFirst] = useState('SP')
  const [second, setSecond] = useState('MG')
  const a = states.data?.find((state) => state.abbreviation === first)
  const b = states.data?.find((state) => state.abbreviation === second)

  return (
    <section className="mt-5 rounded-[22px] border border-line bg-surface p-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center"><div><h2 className="flex items-center gap-2 text-sm font-semibold text-forest-950"><MapPinned className="h-4 w-4 text-forest-700" />Comparação entre estados</h2><p className="mt-1 text-xs text-muted">Compare a composição do recorte territorial oficial. Indicadores estaduais dependem de agregação metodológica própria.</p></div><div className="flex flex-col gap-2 sm:flex-row"><select value={first} onChange={(event) => setFirst(event.target.value)} aria-label="Primeiro estado" className="h-11 rounded-full border border-line bg-white px-4 text-xs text-forest-900">{states.data?.map((state) => <option key={state.ibge_id} value={state.abbreviation}>{state.name}</option>)}</select><select value={second} onChange={(event) => setSecond(event.target.value)} aria-label="Segundo estado" className="h-11 rounded-full border border-line bg-white px-4 text-xs text-forest-900">{states.data?.map((state) => <option key={state.ibge_id} value={state.abbreviation}>{state.name}</option>)}</select></div></div>
      {states.loading && <div className="mt-5"><LoadingBlock label="Consolidando recortes estaduais…" /></div>}
      {states.error && <div className="mt-5"><ErrorBlock message={states.error.message} onRetry={states.refresh} /></div>}
      {a && b && <div className="mt-5 grid gap-4 md:grid-cols-2">{[a, b].map((state, index) => <article key={state.ibge_id} className="rounded-xl bg-[#edf1e9] p-5"><div className="flex items-center justify-between"><div><p className="text-[10px] font-semibold tracking-wide text-forest-700 uppercase">{state.region?.name}</p><h3 className="mt-1 font-display text-[27px] text-forest-950">{state.name}</h3></div><span className={`h-3 w-12 rounded-full ${index === 0 ? 'bg-forest-700' : 'bg-water'}`} /></div><div className="mt-5 grid grid-cols-2 gap-3"><div><p className="font-display text-3xl text-forest-950">{new Intl.NumberFormat('pt-BR').format(state.municipality_count)}</p><p className="mt-1 text-[10px] text-muted">recortes municipais IBGE</p></div><div><p className="font-display text-3xl text-forest-950">—</p><p className="mt-1 text-[10px] text-muted">indicadores agregados</p></div></div><div className="mt-4 h-2 overflow-hidden rounded-full bg-white"><div className={`h-full rounded-full ${index === 0 ? 'bg-forest-700' : 'bg-water'}`} style={{ width: `${Math.max(3, state.municipality_count / Math.max(a.municipality_count, b.municipality_count) * 100)}%` }} /></div></article>)}</div>}
      {states.data && <div className="mt-4"><DataNotice>A contagem inclui o Distrito Federal no recorte municipal do IBGE. Não houve agregação nem imputação de indicadores climáticos ou sociais.</DataNotice></div>}
    </section>
  )
}
