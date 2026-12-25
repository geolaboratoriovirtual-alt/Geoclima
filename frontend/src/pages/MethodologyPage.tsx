import { BookOpen, Braces, Database, Grid3X3, Leaf, Scale } from 'lucide-react'
import { DataNotice, LoadingBlock } from '@/components/Feedback'
import { PageHeader } from '@/components/PageHeader'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

interface Methodology {
  version: string
  conceptual_model: { formula: string; objective: string; missing_values: string; dimensions: Record<string, string>; weights: Record<string, number> }
  normalization: Record<string, unknown>
  sensitivity_analysis: Record<string, unknown>
  spatial_analysis: Record<string, unknown>
  sbn: { approach: string; caveat: string }
  gaps: string[]
}

export default function MethodologyPage() {
  const methodology = useAsync(() => api<Methodology>('/methodology'), [])
  return (
    <div className="page-enter mx-auto max-w-[1200px]">
      <PageHeader eyebrow="Ciência aberta e reproduzível" title="Metodologia e limites" description="Modelo conceitual, transformações, pesos e procedimentos de análise. Toda versão do índice deve conservar seus parâmetros, fontes e período de referência." />
      {methodology.loading && <LoadingBlock label="Consultando versão metodológica…" />}
      {methodology.data && <>
        <div className="mb-5 flex flex-wrap items-center gap-3 rounded-2xl border border-line bg-surface p-4 text-xs"><span className="rounded-full bg-moss-100 px-3 py-1.5 font-semibold text-forest-800">Versão {methodology.data.version}</span><span className="text-muted">Índice sem imputação de valores ausentes</span></div>
        <section className="rounded-[22px] bg-forest-950 p-6 text-white sm:p-8"><Scale className="h-6 w-6 text-moss-300" /><h2 className="mt-4 font-display text-[30px]">Modelo conceitual</h2><p className="mt-3 max-w-3xl text-sm leading-6 text-white/60">{methodology.data.conceptual_model.objective}</p><div className="mt-6 overflow-x-auto rounded-xl border border-white/10 bg-white/5 p-5 text-center font-display text-[24px] whitespace-nowrap text-moss-300">{methodology.data.conceptual_model.formula}</div><div className="mt-6 grid gap-4 md:grid-cols-2">{Object.entries(methodology.data.conceptual_model.dimensions).map(([key, description]) => <div key={key} className="rounded-xl border border-white/10 p-4"><div className="flex items-center justify-between"><h3 className="text-xs font-semibold text-white capitalize">{({ threat: 'Ameaça climática', exposure: 'Exposição', sensitivity: 'Sensibilidade', adaptive_capacity: 'Capacidade adaptativa' } as Record<string, string>)[key] ?? key}</h3><span className="text-xs text-moss-300">{Math.round((methodology.data?.conceptual_model.weights[key] ?? 0) * 100)}%</span></div><p className="mt-2 text-[11px] leading-5 text-white/50">{description}</p></div>)}</div><p className="mt-5 text-xs leading-5 text-moss-300">{methodology.data.conceptual_model.missing_values}</p></section>
        <section className="mt-5 grid gap-5 md:grid-cols-2"><article className="rounded-[22px] border border-line bg-surface p-6"><Braces className="h-5 w-5 text-water" /><h2 className="mt-4 font-display text-[26px] text-forest-950">Normalização</h2><dl className="mt-4 space-y-3">{Object.entries(methodology.data.normalization).map(([key, value]) => <div key={key}><dt className="text-[10px] font-semibold tracking-wide text-forest-700 uppercase">{key.replaceAll('_', ' ')}</dt><dd className="mt-1 text-xs leading-5 text-muted">{String(value)}</dd></div>)}</dl></article><article className="rounded-[22px] border border-line bg-surface p-6"><Scale className="h-5 w-5 text-attention" /><h2 className="mt-4 font-display text-[26px] text-forest-950">Sensibilidade</h2><p className="mt-3 text-xs leading-6 text-muted">{String(methodology.data.sensitivity_analysis.method)}</p><p className="mt-3 text-xs leading-6 text-muted">Os resultados comparam a alteração do escore e da ordenação municipal. Nenhum peso é apresentado como consenso científico definitivo.</p></article></section>
        <section className="mt-5 rounded-[22px] border border-line bg-surface p-6"><Grid3X3 className="h-5 w-5 text-forest-700" /><h2 className="mt-4 font-display text-[26px] text-forest-950">Análise espacial</h2><dl className="mt-4 grid gap-4 md:grid-cols-2">{Object.entries(methodology.data.spatial_analysis).map(([key, value]) => <div key={key} className="rounded-xl bg-[#edf1e9] p-4"><dt className="text-[10px] font-semibold tracking-wide text-forest-700 uppercase">{key.replaceAll('_', ' ')}</dt><dd className="mt-2 text-xs leading-5 text-muted">{Array.isArray(value) ? value.join(', ') : String(value)}</dd></div>)}</dl></section>
        <section className="mt-5 rounded-[22px] bg-[#e8eee2] p-6"><Leaf className="h-5 w-5 text-forest-700" /><h2 className="mt-4 font-display text-[26px] text-forest-950">Soluções baseadas na natureza</h2><p className="mt-3 text-xs leading-6 text-muted">{methodology.data.sbn.approach}</p><div className="mt-4"><DataNotice tone="warning">{methodology.data.sbn.caveat}</DataNotice></div></section>
        <section className="mt-5 rounded-[22px] border border-line bg-surface p-6"><Database className="h-5 w-5 text-water" /><h2 className="mt-4 font-display text-[26px] text-forest-950">Lacunas desta implantação</h2>{methodology.data.gaps.length ? <ul className="mt-4 space-y-2">{methodology.data.gaps.map((gap) => <li key={gap} className="rounded-xl bg-[#f0f2ed] p-3 text-xs leading-5 text-muted">{gap}</li>)}</ul> : <p className="mt-3 text-xs text-muted">Nenhuma lacuna registrada pela API.</p>}</section>
      </>}
      <footer className="mt-8 flex items-start gap-3 border-t border-line pt-6 text-xs leading-5 text-muted"><BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-forest-700" /><p>A plataforma diferencia cobertura territorial, disponibilidade de indicadores e resultados analíticos. Comparações históricas só são válidas entre séries com compatibilidade metodológica registrada.</p></footer>
    </div>
  )
}
