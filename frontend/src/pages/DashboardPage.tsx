import { useState } from 'react'
import { Activity, ArrowRight, CalendarClock, CloudRain, Database, Download, Leaf, MapPinned, ShieldAlert, Sparkles, ThermometerSun } from 'lucide-react'
import { Link } from 'react-router-dom'
import { AlertGuide } from '@/components/AlertGuide'
import { BrazilMap } from '@/components/BrazilMap'
import { ClimateMapSummary } from '@/components/ClimateMapSummary'
import { DisasterAtlasPanel } from '@/components/DisasterAtlasPanel'
import { DataNotice } from '@/components/Feedback'
import { MunicipalitySearch } from '@/components/MunicipalitySearch'
import { StatCard } from '@/components/StatCard'
import { downloadFile, formatDate, formatNumber } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'
import type { DashboardSummary, Municipality, NasaProjectionCoverage, Paginated, State } from '@/types'

type DisasterSummary = { included_rows: number; excluded_rows: number; period: string }

export default function DashboardPage() {
  const [selectedUf, setSelectedUf] = useState<string | null>(null)
  const [selectedMunicipality, setSelectedMunicipality] = useState<Municipality | null>(null)
  const [indicator, setIndicator] = useState<'temperature' | 'precipitation'>('temperature')
  const changeState = (uf: string | null) => { setSelectedUf(uf); setSelectedMunicipality(null) }
  const selectMunicipality = (municipality: Municipality) => { setSelectedUf(municipality.state); setSelectedMunicipality(municipality) }
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState('')
  const summary = useAsync(() => apiDashboard(), [])
  const nasaCoverage = useAsync(async () => (await import('@/lib/api')).api<NasaProjectionCoverage>('/climate/nasa-projection/coverage'), [])
  const disasters = useAsync(async () => (await import('@/lib/api')).api<DisasterSummary>('/climate/disasters/summary'), [])
  const states = useAsync(async () => (await import('@/lib/api')).api<State[]>('/territories/states'), [])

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
    <header className="mb-6 rounded-[24px] border border-[#d5e4db] bg-white px-6 py-7 shadow-[0_8px_30px_rgba(20,65,49,.04)] sm:px-8 sm:py-9">
      <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end"><div className="max-w-3xl"><p className="flex items-center gap-2 text-xs font-bold tracking-[.16em] text-forest-700 uppercase"><Sparkles className="h-4 w-4" />Painel de cenários · Brasil</p><h1 className="mt-3 font-display text-[36px] leading-[1.08] text-forest-950 sm:text-[46px]">Como pode ser o clima<br className="hidden sm:block" /> da sua cidade?</h1><p className="mt-4 max-w-2xl text-base leading-7 text-forest-800">Escolha uma pergunta, encontre um município e explore como a temperatura e a chuva podem mudar no futuro.</p></div>
      <Link to="/municipio/3106200" className="inline-flex min-h-11 w-fit shrink-0 items-center gap-2 rounded-full border border-forest-800 bg-white px-5 text-sm font-bold text-forest-900 transition hover:bg-moss-100">Ver exemplo: Belo Horizonte <ArrowRight className="h-4 w-4" /></Link></div>
      <div className="mt-7 border-t border-[#e1ebe4] pt-6"><h2 className="text-base font-bold text-forest-950">Acesso rápido: o que você deseja explorar?</h2><div className="mt-3 grid gap-3 sm:grid-cols-2">{([{ value: 'temperature', icon: ThermometerSun, title: 'Como pode mudar a temperatura?', detail: 'Temperatura média anual' }, { value: 'precipitation', icon: CloudRain, title: 'Como pode mudar a chuva?', detail: 'Precipitação anual' }] as const).map(({ value, icon: Icon, title, detail }) => <button key={value} type="button" aria-pressed={indicator === value} onClick={() => setIndicator(value)} className={`flex min-h-20 items-center gap-4 rounded-2xl border p-4 text-left transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest-900 ${indicator === value ? 'border-forest-700 bg-[#e8f3e8] ring-1 ring-forest-700' : 'border-[#dce8df] bg-[#f8fbf8] hover:border-forest-700'}`}><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white text-forest-800"><Icon className="h-5 w-5" /></span><span><span className="block text-base font-bold text-forest-950">{title}</span><span className="mt-1 block text-sm text-forest-800">{detail}</span></span></button>)}</div><p className="mt-3 text-sm leading-6 text-forest-800">A pergunta selecionada destaca o indicador no resultado do município. O mapa mostra limites territoriais, não uma camada de projeção climática.</p></div>
    </header>

    <section aria-labelledby="guide-title" className="mb-6 rounded-[22px] border border-[#cbded0] bg-white px-5 py-5 shadow-[0_8px_28px_rgba(24,75,55,.05)] sm:px-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:gap-8">
        <div className="lg:max-w-52"><p className="text-xs font-bold tracking-[.14em] text-forest-700 uppercase">Comece por aqui</p><h2 id="guide-title" className="mt-1 font-display text-[25px] leading-tight text-forest-950">Explore em 3 passos</h2></div>
        <ol className="grid flex-1 gap-3 sm:grid-cols-3">
          <li className="flex items-start gap-3"><span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-moss-100 text-sm font-bold text-forest-900">1</span><span className="pt-1 text-sm leading-5 text-forest-900"><strong>Escolha uma cidade</strong> pela busca ou pelo mapa.</span></li>
          <li className="flex items-start gap-3"><span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#e2eef1] text-sm font-bold text-forest-900">2</span><span className="pt-1 text-sm leading-5 text-forest-900"><strong>Veja o cenário</strong> climático disponível.</span></li>
          <li className="flex items-start gap-3"><span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#f9eadc] text-sm font-bold text-forest-900">3</span><span className="pt-1 text-sm leading-5 text-forest-900"><strong>Consulte as fontes</strong> e os cuidados de interpretação.</span></li>
        </ol>
      </div>
    </section>

    <section aria-label="Explorar o mapa e as projeções" className="overflow-hidden rounded-[26px] border border-[#d7e4d8] bg-[#e8f2e8] p-3 shadow-[0_14px_48px_rgba(24,75,55,.08)] sm:p-4">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3 px-2 pt-2 sm:px-3"><div><p className="text-xs font-bold tracking-[.14em] text-forest-700 uppercase">Explore o cenário</p><h2 className="mt-1 font-display text-[28px] text-forest-950">Território e projeção climática</h2></div><p className="max-w-md text-sm leading-6 text-forest-800">Selecione uma cidade para consultar seus resultados e escolha o período desejado.</p></div>
      <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="min-w-0 overflow-hidden rounded-[20px] bg-white">
          <div className="relative z-20 border-b border-[#e2ebe1] p-5 sm:p-6"><div className="mb-4 flex flex-wrap items-end justify-between gap-3"><div><p className="text-[10px] font-bold tracking-[.16em] text-[#478364] uppercase">01 / Explore o território</p><h2 className="mt-1 font-display text-[29px] leading-tight text-forest-950">Encontre sua cidade no mapa</h2></div><span className="rounded-full bg-[#eaf4de] px-3 py-1.5 text-[10px] font-bold text-[#3f714d]">Brasil · malha IBGE</span></div><div className="flex flex-col gap-2 sm:flex-row"><div className="min-w-0 flex-1"><MunicipalitySearch label="Pesquisar cidade no mapa" placeholder="Pesquise uma cidade pelo nome ou código IBGE…" onSelect={selectMunicipality} /></div><select value={selectedUf ?? ''} onChange={(event) => changeState(event.target.value || null)} aria-label="Selecionar estado" className="h-11 rounded-full border border-line bg-white px-4 text-sm font-medium text-forest-900 outline-none focus:border-forest-700"><option value="">Todos os estados</option>{states.data?.map((state) => <option key={state.ibge_id} value={state.abbreviation}>{state.name}</option>)}</select></div></div>
          <div className="p-2 sm:p-3"><BrazilMap selectedUf={selectedUf} onStateChange={changeState} focusMunicipality={selectedMunicipality?.ibge_id} onMunicipalitySelect={selectMunicipality} /></div>
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 pb-4 text-xs leading-5 text-forest-800"><span>Fonte: malha municipal local 2025 (IBGE); serviço oficial como alternativa · mapa territorial, sem projeção climática</span><span className="inline-flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-[#ed885e]" />Destaque de seleção, não nível de risco</span></div>
        </div>
        <ClimateMapSummary key={selectedMunicipality?.ibge_id ?? 'empty'} municipality={selectedMunicipality} indicator={indicator} />
      </div>
    </section>
    <div className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(300px,420px)]"><section className="rounded-[22px] border border-[#d6e6db] bg-[#f1f8ec] p-6"><p className="text-[10px] font-bold tracking-[.16em] text-[#478364] uppercase">Ciência com transparência</p><h2 className="mt-3 font-display text-[27px] leading-tight text-forest-950">Como interpretar este cenário?</h2><p className="mt-3 max-w-2xl text-base leading-7 text-forest-800">A projeção apresenta uma possibilidade para o período escolhido, não o tempo de um dia específico. Ela compara três modelos no cenário escolhido; a faixa mostra divergências, não probabilidades. Na ficha municipal, a comparação com cidades candidatas a clima semelhante é experimental e usa referências históricas.</p><Link to="/metodologia" className="mt-4 inline-flex min-h-11 items-center gap-2 text-sm font-bold text-forest-800 underline underline-offset-4">Conhecer a metodologia <ArrowRight className="h-4 w-4" /></Link></section><AlertGuide /></div>

    <section className="mt-8"><div className="mb-4 flex flex-wrap items-end justify-between gap-4"><div><p className="text-[9px] font-bold tracking-[.18em] text-forest-700 uppercase">Panorama nacional</p><h2 className="mt-1 font-display text-[28px] text-forest-950">O território em números</h2></div><button onClick={exportCatalog} disabled={exporting} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-line bg-surface px-5 text-xs font-semibold text-forest-900 transition hover:bg-moss-100 disabled:opacity-60"><Download className="h-4 w-4" />{exporting ? 'Exportando…' : 'Exportar catálogo'}</button></div>{exportError && <p className="mb-4 text-xs text-alert">{exportError}</p>}<div aria-label="Indicadores nacionais" className="grid grid-cols-2 gap-3 xl:grid-cols-4"><StatCard label="Territórios mapeados" value={formatNumber(summary.data?.total_municipalities)} note="Recorte municipal oficial do IBGE, incluindo o DF" icon={MapPinned} /><StatCard label="Com projeção NASA" value={nasaCoverage.loading ? 'Carregando…' : formatNumber(nasaCoverage.data?.available)} note={nasaCoverage.error ? 'Cobertura NASA indisponível' : nasaCoverage.data?.scope === 'national' ? `${formatNumber(nasaCoverage.data.available)} de ${formatNumber(nasaCoverage.data.total)} territórios · ${formatNumber(nasaCoverage.data.unavailable)} indisponíveis · ${nasaCoverage.data.scenario}, ${nasaCoverage.data.future_period}` : nasaCoverage.data ? 'Piloto limitado; cobertura nacional indisponível' : 'Consultando cobertura NASA'} icon={Database} tone="blue" /><StatCard label="Desastres registrados" value={disasters.loading ? 'Carregando…' : formatNumber(disasters.data?.included_rows)} note={disasters.error ? 'Catálogo Atlas indisponível' : disasters.data ? `Atlas ${disasters.data.period} · registros, não eventos únicos` : 'Consultando Atlas'} icon={CloudRain} tone="orange" /><StatCard label="Áreas prioritárias" value={formatNumber(summary.data?.priority_areas)} note={summary.data?.priority_areas == null ? 'Índice ainda não calculado' : 'Prioridade para resiliência climática'} icon={ShieldAlert} tone="red" /></div></section>

    <section className="mt-8" aria-label="Busca do histórico de desastres"><div className="mb-4 rounded-[22px] border border-line bg-white p-5 sm:p-6"><p className="text-xs font-bold tracking-wide text-forest-700 uppercase">Histórico oficial</p><h2 className="mt-2 font-display text-[27px] text-forest-950">Consulte os desastres por município</h2><p className="mt-2 text-sm leading-6 text-muted">Selecione uma cidade no mapa ou na busca para explorar os registros do Atlas.</p><div className="relative z-30 mt-4 max-w-xl"><MunicipalitySearch label="Buscar município para histórico de desastres" placeholder="Busque o município ou código IBGE…" onSelect={selectMunicipality} /></div></div>{selectedMunicipality && <DisasterAtlasPanel key={selectedMunicipality.ibge_id} ibgeId={selectedMunicipality.ibge_id} municipalityName={selectedMunicipality.name} />}</section>

    <section className="mt-8"><div className="mb-4 flex items-end justify-between"><div><p className="text-[9px] font-bold tracking-[.18em] text-forest-700 uppercase">Módulos de análise</p><h2 className="mt-1 font-display text-[28px] text-forest-950">Do diagnóstico à ação</h2></div></div><div className="grid gap-4 md:grid-cols-3">{[
      { to: '/vulnerabilidade', icon: Activity, number: '01', title: 'Vulnerabilidade climática', text: 'Ameaça, exposição, sensibilidade e capacidade adaptativa em um modelo conceitual explícito.' },
      { to: '/resiliencia', icon: Leaf, number: '02', title: 'Soluções baseadas na natureza', text: 'Triagem territorial para arborização, jardins de chuva, corredores ecológicos e outras intervenções.' },
      { to: '/observatorio', icon: Database, number: '03', title: 'Geografia e estatística', text: 'Comparações, séries históricas, exportações e análise de autocorrelação espacial reproduzível.' },
    ].map(({ to, icon: Icon, number, title, text }) => <Link key={to} to={to} className="group rounded-[20px] border border-line bg-surface p-6 transition hover:-translate-y-1 hover:border-moss-300 hover:shadow-[0_12px_30px_rgba(16,46,39,.07)]"><div className="flex items-center justify-between"><Icon className="h-5 w-5 text-forest-700" /><span className="font-display text-lg text-line">{number}</span></div><h3 className="mt-6 font-display text-[23px] leading-tight text-forest-950">{title}</h3><p className="mt-3 text-sm leading-6 text-forest-800">{text}</p><span className="mt-5 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-forest-800">Acessar módulo<ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-1" /></span></Link>)}</div></section>
    <div className="mt-6 grid gap-4 md:grid-cols-[1fr_auto]"><DataNotice>Os cartões com “Não disponível” representam dados ainda não integrados ou indicadores não calculados. Eles não indicam ausência de eventos ou valor zero. A cobertura NASA refere-se a projeções exploratórias, não a observações meteorológicas, alertas ou risco.</DataNotice><Link to="/central-de-dados" className="flex min-h-11 items-center gap-2 text-xs font-semibold text-forest-800"><CalendarClock className="h-4 w-4" />Última atualização: {formatDate(summary.data?.last_update)} <ArrowRight className="h-4 w-4" /></Link></div>
  </div>
}
