import { useState } from 'react'
import { Droplets, Leaf, Mountain, Route, Sprout, Trees, Waves } from 'lucide-react'
import { DataNotice, EmptyState, ErrorBlock, LoadingBlock } from '@/components/Feedback'
import { MunicipalitySearch } from '@/components/MunicipalitySearch'
import { PageHeader } from '@/components/PageHeader'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'
import type { Municipality } from '@/types'

const solutions = [
  { name: 'Arborização urbana', icon: Trees, criterion: 'Déficit de vegetação, densidade populacional e disponibilidade territorial.' },
  { name: 'Jardins de chuva', icon: Droplets, criterion: 'Impermeabilização, drenagem, declividade e áreas sujeitas a inundação.' },
  { name: 'Parques inundáveis', icon: Waves, criterion: 'Proximidade de drenagens, inundações e disponibilidade de áreas abertas.' },
  { name: 'Matas ciliares', icon: Leaf, criterion: 'Proximidade de cursos d’água, déficit vegetal e restrições ambientais.' },
  { name: 'Áreas verdes', icon: Sprout, criterion: 'Déficit de vegetação, densidade populacional e conectividade ecológica.' },
  { name: 'Corredores ecológicos', icon: Route, criterion: 'Fragmentos de vegetação, conectividade e uso e cobertura da terra.' },
  { name: 'Áreas degradadas', icon: Mountain, criterion: 'Degradação, declividade, cobertura e restrições legais.' },
  { name: 'Solo permeável', icon: Droplets, criterion: 'Impermeabilização, drenagem urbana e recorrência de alagamentos.' },
  { name: 'Recarga hídrica', icon: Waves, criterion: 'Áreas de recarga, cobertura do solo, declividade e uso da terra.' },
]

interface Opportunity { id?: number; type?: string; solution_type?: string; name?: string; score?: number | null; criteria?: Record<string, unknown>; explanation?: string; [key: string]: unknown }

export default function ResiliencePage() {
  const [selected, setSelected] = useState<Municipality | null>(null)
  const [filter, setFilter] = useState('Todos')
  const opportunities = useAsync(() => selected ? api<Opportunity[]>(`/sbn/opportunities/${selected.ibge_id}`) : Promise.resolve([]), [selected?.ibge_id])
  const visible = filter === 'Todos' ? solutions : solutions.filter((solution) => solution.name === filter)

  return (
    <div className="page-enter mx-auto max-w-[1500px]">
      <PageHeader eyebrow="Cidades resilientes" title="Natureza como infraestrutura climática" description="Triagem territorial para identificar onde soluções baseadas na natureza podem contribuir para adaptação, drenagem, biodiversidade e qualidade de vida." />
      <DataNotice tone="warning"><strong>Triagem preliminar.</strong> Os resultados não substituem vistorias, estudos de engenharia, análise fundiária, consulta às comunidades ou licenciamento ambiental.</DataNotice>
      <div className="mt-6 grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div><MunicipalitySearch onSelect={setSelected} placeholder="Buscar município para triagem de oportunidades…" /></div>
        <select value={filter} onChange={(event) => setFilter(event.target.value)} className="h-11 rounded-full border border-line bg-surface px-4 text-xs text-forest-900" aria-label="Filtrar solução"><option>Todos</option>{solutions.map((solution) => <option key={solution.name}>{solution.name}</option>)}</select>
      </div>

      {selected && <section className="mt-6 rounded-[22px] border border-line bg-surface p-6"><p className="text-[10px] font-bold tracking-[.15em] text-forest-700 uppercase">Território em análise</p><h2 className="mt-1 font-display text-[30px] text-forest-950">{selected.name} / {selected.state}</h2><div className="mt-5">{opportunities.loading && <LoadingBlock label="Consultando oportunidades de SbN…" />}{opportunities.error && <ErrorBlock message={opportunities.error.message} onRetry={opportunities.refresh} />}{!opportunities.loading && !opportunities.error && opportunities.data?.length === 0 && <EmptyState icon={<Leaf className="h-5 w-5" />} title="Nenhuma oportunidade calculada" description="O município ainda não possui o conjunto de camadas necessário para a triagem. Nenhum escore foi estimado ou preenchido automaticamente." />}{opportunities.data && opportunities.data.length > 0 && <div className="grid gap-3 md:grid-cols-2">{opportunities.data.map((item, index) => <article key={String(item.id ?? index)} className="rounded-xl border border-line p-4"><h3 className="text-sm font-semibold">{String(item.name ?? item.solution_type ?? item.type ?? 'Oportunidade SbN')}</h3><p className="mt-2 text-xs text-muted">Escore: {item.score == null ? 'Não disponível' : Number(item.score).toFixed(3)}</p>{item.explanation && <p className="mt-2 text-xs leading-5 text-muted">{item.explanation}</p>}</article>)}</div>}</div></section>}

      <section className="mt-8"><div className="mb-5"><p className="text-[10px] font-bold tracking-[.16em] text-forest-700 uppercase">Portfólio de intervenções</p><h2 className="mt-1 font-display text-[30px] text-forest-950">Nove frentes de adaptação</h2></div><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{visible.map(({ name, icon: Icon, criterion }) => <article key={name} className="group rounded-[20px] border border-line bg-surface p-5 transition hover:border-moss-300 hover:shadow-[0_8px_24px_rgba(16,46,39,.05)]"><div className="flex items-start justify-between"><span className="flex h-10 w-10 items-center justify-center rounded-xl bg-moss-100 text-forest-800"><Icon className="h-5 w-5" /></span><span className="font-display text-lg text-line">{String(solutions.findIndex((item) => item.name === name) + 1).padStart(2, '0')}</span></div><h3 className="mt-5 font-display text-[23px] text-forest-950">{name}</h3><p className="mt-3 text-xs leading-5 text-muted">{criterion}</p><div className="mt-4 border-t border-line pt-3 text-[10px] text-muted">Escore disponível somente com dados municipais</div></article>)}</div></section>
      <section className="mt-8 rounded-[22px] bg-forest-950 p-6 text-white sm:p-8"><div className="grid gap-6 md:grid-cols-3">{['Observar as camadas', 'Aplicar regras explícitas', 'Validar em campo'].map((title, index) => <div key={title}><span className="font-display text-2xl text-moss-300">0{index + 1}</span><h3 className="mt-3 text-sm font-semibold">{title}</h3><p className="mt-2 text-xs leading-5 text-white/55">{['Declividade, drenagem, vegetação, população, uso do solo e restrições legais.', 'Critérios atendidos, limiares e escore determinístico documentados por ficha.', 'Checagem fundiária, ambiental, técnica e comunitária antes de qualquer intervenção.'][index]}</p></div>)}</div></section>
    </div>
  )
}
