import { useState } from 'react'
import { Activity, ArrowRight, CalendarClock, CloudRain, Database, Download, Leaf, MapPinned, ShieldAlert, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { AlertGuide } from '@/components/AlertGuide'
import { BrazilMap } from '@/components/BrazilMap'
import { ClimateMapSummary } from '@/components/ClimateMapSummary'
import { DataNotice } from '@/components/Feedback'
import { MunicipalitySearch } from '@/components/MunicipalitySearch'
import { StatCard } from '@/components/StatCard'
import { downloadFile, formatDate, formatNumber } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'
import type { DashboardSummary, Municipality, Paginated, State } from '@/types'

export default function DashboardPage() {
  const [selectedUf, setSelectedUf] = useState<string | null>(null)
  const [selectedMunicipality, setSelectedMunicipality] = useState<Municipality | null>(null)
  const changeState = (uf: string | null) => { setSelectedUf(uf); setSelectedMunicipality(null) }
  const selectMunicipality = (municipality: Municipality) => { setSelectedUf(municipality.state); setSelectedMunicipality(municipality) }
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState('')
  const summary = useAsync(() => apiDashboard(), [])
  const states = useAsync(async () => (await import('@/lib/api')).api<State[]>('/territories/states'), [])
  const currentState = states.data?.find((state) => state.abbreviation === selectedUf)

  async function apiDashboard() {
    const { api } = await import('@/lib/api')
    const [overview, catalog] = await Promise.all([
      api<DashboardSummary>('/dashboard/summary'),
      api<Paginated<Municipality>>('/territories/municipios?page=1&page_size=1'),
    ])
    return { ...overview, total_municipalities: overview.total_municipalities ?? catalog.total }
  }

  const exportCatalog = async () => {
    setExporting(true); setExportError('')
    try { await downloadFile(`/exports/municipalities.csv${selectedUf ? `?state=${selectedUf}` : ''}`, `municipios_${selectedUf ?? 'br'}.csv`) }
    catch (reason) { setExportError(reason instanceof Error ? reason.message : 'Falha na exportação.') }
    finally { setExporting(false) }
  }

  return <div className="page-enter mx-auto max-w-[1600px]">
    <header className="mb-6 flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
      <div className="max-w-3xl"><p className="flex items-center gap-2 text-[10px] font-bold tracking-[.2em] text-forest-700 uppercase"><Sparkles className="h-3.5 w-3.5" />Observatório climático · Brasil</p><h1 className="mt-3 font-display text-[38px] leading-[1.05] text-forest-950 sm:text-[48px] xl:text-[56px]">Como pode ser o clima<br className="hidden sm:block" /> da sua cidade?</h1><p className="mt-4 max-w-2xl text-sm leading-6 text-muted">Explore cenários para o futuro e conheça caminhos para proteger pessoas, natureza e território.</p></div>
      <Link to="/municipio/3106200" className="inline-flex min-h-11 w-fit shrink-0 items-center gap-2 rounded-full border border-forest-800 bg-white px-5 text-xs font-bold text-forest-900 transition hover:bg-moss-100">Ver exemplo: Belo Horizonte <ArrowRight className="h-4 w-4" /></Link>
    </header>

    <section aria-label="Explorar o mapa e os alertas" className="overflow-hidden rounded-[26px] border border-[#d7e4d8] bg-[#e8f2e8] p-3 shadow-[0_14px_48px_rgba(24,75,55,.08)] sm:p-4">
      <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0 overflow-hidden rounded-[20px] bg-white">
          <div className="relative z-20 border-b border-[#e2ebe1] p-5 sm:p-6"><div className="mb-4 flex flex-wrap items-end justify-between gap-3"><div><p className="text-[10px] font-bold tracking-[.16em] text-[#478364] uppercase">01 / Explore o território</p><h2 className="mt-1 font-display text-[29px] leading-tight text-forest-950">Encontre sua cidade no mapa</h2></div><span className="rounded-full bg-[#eaf4de] px-3 py-1.5 text-[10px] font-bold text-[#3f714d]">Brasil · malha IBGE</span></div><div className="flex flex-col gap-2 sm:flex-row"><div className="min-w-0 flex-1"><MunicipalitySearch label="Pesquisar cidade no mapa" placeholder="Pesquise uma cidade pelo nome ou código IBGE…" onSelect={selectMunicipality} /></div><select value={selectedUf ?? ''} onChange={(event) => changeState(event.target.value || null)} aria-label="Selecionar estado" className="h-11 rounded-full border border-line bg-white px-4 text-xs font-medium text-forest-900 outline-none focus:border-forest-700"><option value="">Todos os estados</option>{states.data?.map((state) => <option key={state.ibge_id} value={state.abbreviation}>{state.name}</option>)}</select></div></div>
          <div className="p-2 sm:p-3"><BrazilMap selectedUf={selectedUf} onStateChange={changeState} focusMunicipality={selectedMunicipality?.ibge_id} onMunicipalitySelect={selectMunicipality} /></div>
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 pb-4 text-[10px] text-muted"><span>Fonte: malha municipal local 2025 (IBGE); serviço oficial como alternativa · {currentState ? `${currentState.name}: selecione um município` : 'selecione um estado no mapa'}</span><span className="inline-flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-[#ed885e]" />Destaque de seleção, não nível de risco</span></div>
        </div>
        <ClimateMapSummary key={selectedMunicipality?.ibge_id ?? 'empty'} municipality={selectedMunicipality} />
      </div>
    </section>
    <div className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(300px,420px)]"><section className="rounded-[22px] border border-[#d6e6db] bg-[#f1f8ec] p-6"><p className="text-[10px] font-bold tracking-[.16em] text-[#478364] uppercase">Ciência com transparência</p><h2 className="mt-3 font-display text-[27px] leading-tight text-forest-950">Como interpretar este cenário?</h2><p className="mt-3 max-w-2xl text-sm leading-6 text-forest-800">A projeção mostra uma possibilidade para 2061–2080, não o tempo de um dia específico. A comparação com cidades de clima análogo ainda não está implementada: ela exige uma metodologia e dados sazonais adequados.</p><Link to="/metodologia" className="mt-4 inline-flex min-h-10 items-center gap-2 text-xs font-bold text-forest-800 underline underline-offset-4">Conhecer a metodologia <ArrowRight className="h-4 w-4" /></Link></section><AlertGuide /></div>

    <section className="mt-8"><div className="mb-4 flex flex-wrap items-end justify-between gap-4"><div><p className="text-[9px] font-bold tracking-[.18em] text-forest-700 uppercase">Panorama nacional</p><h2 className="mt-1 font-display text-[28px] text-forest-950">O território em números</h2></div><button onClick={exportCatalog} disabled={exporting} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-line bg-surface px-5 text-xs font-semibold text-forest-900 transition hover:bg-moss-100 disabled:opacity-60"><Download className="h-4 w-4" />{exporting ? 'Exportando…' : 'Exportar catálogo'}</button></div>{exportError && <p className="mb-4 text-xs text-alert">{exportError}</p>}<div aria-label="Indicadores nacionais" className="grid grid-cols-2 gap-3 xl:grid-cols-4"><StatCard label="Territórios mapeados" value={formatNumber(summary.data?.total_municipalities)} note="Recorte municipal oficial do IBGE, incluindo o DF" icon={MapPinned} /><StatCard label="Com dados integrados" value={formatNumber(summary.data?.municipalities_with_data)} note={summary.data?.municipalities_with_data == null ? 'Cobertura ainda não calculada' : 'Municípios com indicadores'} icon={Database} tone="blue" /><StatCard label="Eventos climáticos" value={formatNumber(summary.data?.climate_events)} note={summary.data?.climate_events == null ? 'Fontes de eventos pendentes' : 'Registros históricos disponíveis'} icon={CloudRain} tone="orange" /><StatCard label="Áreas prioritárias" value={formatNumber(summary.data?.priority_areas)} note={summary.data?.priority_areas == null ? 'Índice ainda não calculado' : 'Prioridade para resiliência climática'} icon={ShieldAlert} tone="red" /></div></section>

    <section className="mt-8"><div className="mb-4 flex items-end justify-between"><div><p className="text-[9px] font-bold tracking-[.18em] text-forest-700 uppercase">Módulos de análise</p><h2 className="mt-1 font-display text-[28px] text-forest-950">Do diagnóstico à ação</h2></div></div><div className="grid gap-4 md:grid-cols-3">{[
      { to: '/vulnerabilidade', icon: Activity, number: '01', title: 'Vulnerabilidade climática', text: 'Ameaça, exposição, sensibilidade e capacidade adaptativa em um modelo conceitual explícito.' },
      { to: '/resiliencia', icon: Leaf, number: '02', title: 'Soluções baseadas na natureza', text: 'Triagem territorial para arborização, jardins de chuva, corredores ecológicos e outras intervenções.' },
      { to: '/observatorio', icon: Database, number: '03', title: 'Geografia e estatística', text: 'Comparações, séries históricas, exportações e análise de autocorrelação espacial reproduzível.' },
    ].map(({ to, icon: Icon, number, title, text }) => <Link key={to} to={to} className="group rounded-[20px] border border-line bg-surface p-6 transition hover:-translate-y-1 hover:border-moss-300 hover:shadow-[0_12px_30px_rgba(16,46,39,.07)]"><div className="flex items-center justify-between"><Icon className="h-5 w-5 text-forest-700" /><span className="font-display text-lg text-line">{number}</span></div><h3 className="mt-6 font-display text-[23px] leading-tight text-forest-950">{title}</h3><p className="mt-3 text-xs leading-5 text-muted">{text}</p><span className="mt-5 inline-flex items-center gap-2 text-[11px] font-semibold text-forest-800">Acessar módulo<ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-1" /></span></Link>)}</div></section>
    <div className="mt-6 grid gap-4 md:grid-cols-[1fr_auto]"><DataNotice>Os cartões com “—” representam dados ainda não integrados. Eles não indicam ausência de eventos ou valor zero.</DataNotice><Link to="/central-de-dados" className="flex min-h-11 items-center gap-2 text-xs font-semibold text-forest-800"><CalendarClock className="h-4 w-4" />Última atualização: {formatDate(summary.data?.last_update)} <ArrowRight className="h-4 w-4" /></Link></div>
  </div>
}
