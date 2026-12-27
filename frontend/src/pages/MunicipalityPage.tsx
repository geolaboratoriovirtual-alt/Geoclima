import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, BookOpen, CalendarDays, Check, CloudRain, Database, FileDown, GitCompareArrows, Leaf, MapPin } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { AdaptationGuide } from '@/components/AdaptationGuide'
import { BrazilMap } from '@/components/BrazilMap'
import { ClimateProjectionPanel } from '@/components/ClimateProjectionPanel'
import { NasaProjectionPanel } from '@/components/NasaProjectionPanel'
import { ClimateAnalogPanel } from '@/components/ClimateAnalogPanel'
import { CurrentClimatePanel } from '@/components/CurrentClimatePanel'
import { EnsoPilotPanel } from '@/components/EnsoPilotPanel'
import { DataNotice, EmptyState, ErrorBlock, LoadingBlock } from '@/components/Feedback'
import { LocalSoilPanel } from '@/components/LocalSoilPanel'
import { LocalTerritoryPanel } from '@/components/LocalTerritoryPanel'
import { RiskZonesPanel } from '@/components/RiskZonesPanel'
import { WeatherRecordsPanel } from '@/components/WeatherRecordsPanel'
import { api, downloadFile, formatNumber } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'
import { useTerritory } from '@/context/TerritoryContext'
import type { LocalTerritoryData, MunicipalityDetail } from '@/types'

type Tab = 'resumo' | 'indicadores' | 'eventos' | 'fontes'

function ClimateProjectionChoice({ ibgeId, municipalityName }: { ibgeId: string; municipalityName: string }) {
  const [nasaUnavailable, setNasaUnavailable] = useState(false)
  const fallback = useCallback(() => setNasaUnavailable(true), [])
  return nasaUnavailable ? <ClimateProjectionPanel ibgeId={ibgeId} municipalityName={municipalityName} pilotFallback /> : <NasaProjectionPanel ibgeId={ibgeId} municipalityName={municipalityName} onUnavailable={fallback} />
}

export default function MunicipalityPage() {
  const { ibgeId = '' } = useParams()
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>('resumo')
  const [mapUf, setMapUf] = useState<string | null>(null)
  const [exportMessage, setExportMessage] = useState('')
  const { compared, addComparison } = useTerritory()
  const detail = useAsync(() => api<MunicipalityDetail>(`/territories/municipalities/${ibgeId}`), [ibgeId])
  const sbn = useAsync(() => api<Array<Record<string, unknown>>>(`/sbn/opportunities/${ibgeId}`), [ibgeId])
  const local = useAsync(() => api<LocalTerritoryData>(`/local-data/municipalities/${ibgeId}`), [ibgeId])
  const isCompared = compared.some((item) => item.ibge_id === ibgeId)
  const localData = !local.loading && !local.error && local.data?.ibge_id === ibgeId ? local.data : null

  useEffect(() => { setMapUf(null) }, [ibgeId])

  const exportPdf = async () => {
    setExportMessage('')
    try { await downloadFile(`/exports/municipalities/${ibgeId}.pdf`, `municipio_${ibgeId}.pdf`) }
    catch (reason) { setExportMessage(reason instanceof Error ? reason.message : 'Falha ao gerar o relatório.') }
  }

  if (detail.loading) return <LoadingBlock label="Abrindo ficha territorial oficial…" />
  if (detail.error) return <ErrorBlock message={detail.error.message} onRetry={detail.refresh} />
  if (!detail.data || detail.data.ibge_id !== ibgeId) return <LoadingBlock label="Abrindo ficha territorial oficial…" />
  const municipality = detail.data
  const populationIndicator = municipality.indicators.find((indicator) => indicator.code?.toLowerCase().includes('popul') && typeof indicator.value === 'number')

  return (
    <div className="page-enter mx-auto max-w-[1450px]">
      <button onClick={() => navigate(-1)} className="mb-5 inline-flex min-h-10 items-center gap-2 text-xs font-semibold text-forest-800 hover:text-forest-700"><ArrowLeft className="h-4 w-4" />Voltar ao território</button>
      <header className="overflow-hidden rounded-[24px] bg-forest-950 text-white">
        <div className="grid lg:grid-cols-[1fr_360px]"><div className="p-6 sm:p-8"><div className="flex items-center gap-2 text-[10px] font-semibold tracking-[.16em] text-moss-300 uppercase"><MapPin className="h-4 w-4" />Ficha municipal · Brasil</div><h1 className="mt-4 font-display text-[42px] leading-none font-medium sm:text-[52px]">{municipality.name}</h1><p className="mt-3 text-sm text-white/60">{municipality.state_name} / {municipality.state} · Região {municipality.region?.name ?? 'Não disponível'}</p><div className="mt-6 flex flex-wrap gap-2"><span className="rounded-full bg-white/8 px-3 py-2 text-[10px] text-white/70">Código IBGE <strong className="ml-1 text-white">{municipality.ibge_id}</strong></span><span className="rounded-full bg-white/8 px-3 py-2 text-[10px] text-white/70">Situação <strong className="ml-1 text-moss-300">Território oficial</strong></span></div><div className="mt-7 flex flex-wrap gap-3"><button onClick={() => addComparison(municipality)} disabled={isCompared} className="inline-flex min-h-11 items-center gap-2 rounded-full bg-moss-300 px-5 text-xs font-bold text-forest-950 hover:bg-moss-100 disabled:opacity-70">{isCompared ? <Check className="h-4 w-4" /> : <GitCompareArrows className="h-4 w-4" />}{isCompared ? 'Na comparação' : 'Comparar município'}</button><button onClick={exportPdf} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-white/20 px-5 text-xs font-semibold text-white hover:bg-white/10"><FileDown className="h-4 w-4" />Relatório PDF</button></div>{exportMessage && <p className="mt-3 max-w-xl text-[11px] leading-5 text-moss-300">{exportMessage}</p>}</div><div className="min-h-[300px] bg-[#edf1e9] p-3 text-ink"><BrazilMap compact selectedUf={mapUf ?? municipality.state} onStateChange={setMapUf} focusMunicipality={municipality.ibge_id} localVegetationAvailable={localData?.vegetation_available === true} localSoilAvailable={localData?.soil_available === true} /></div></div>
      </header>

      <nav aria-label="Seções da ficha" className="scrollbar-thin mt-5 flex gap-1 overflow-x-auto rounded-full border border-line bg-surface p-1.5">{([['resumo', 'Resumo territorial'], ['indicadores', 'Indicadores'], ['eventos', 'Eventos extremos'], ['fontes', 'Fontes e rastreio']] as Array<[Tab, string]>).map(([id, label]) => <button key={id} onClick={() => setTab(id)} className={`min-h-10 flex-1 rounded-full px-4 text-xs font-semibold whitespace-nowrap transition ${tab === id ? 'bg-forest-900 text-white' : 'text-muted hover:bg-moss-100 hover:text-forest-900'}`}>{label}</button>)}</nav>

      {tab === 'resumo' && <div className="mt-5 grid grid-cols-[minmax(0,1fr)] gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="min-w-0 space-y-5"><CurrentClimatePanel key={`current-${ibgeId}`} ibgeId={ibgeId} /><WeatherRecordsPanel key={`weather-${ibgeId}`} ibgeId={ibgeId} /><EnsoPilotPanel key={`enso-${ibgeId}`} ibgeId={ibgeId} /><ClimateProjectionChoice key={ibgeId} ibgeId={ibgeId} municipalityName={municipality.name} /><ClimateAnalogPanel key={`analog-${ibgeId}`} ibgeId={ibgeId} /><section className="rounded-[22px] border border-line bg-surface p-6"><h2 className="font-display text-[27px] text-forest-950">Panorama dos dados</h2><p className="mt-2 text-xs leading-5 text-muted">A ficha apresenta somente registros rastreáveis. A ausência de um indicador não significa valor zero.</p><div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">{[['População', populationIndicator ? formatNumber(Number(populationIndicator.value)) : formatNumber(localData?.population?.value), populationIndicator?.reference_year ? `Habitantes · ${populationIndicator.reference_year}` : localData?.population ? 'Estimativa local · 2026' : 'Habitantes'], ['Vulnerabilidade', municipality.vulnerability_index ? 'Disponível' : null, 'Índice composto'], ['Indicadores', municipality.indicators.length, 'Registros integrados'], ['Oportunidades SbN', sbn.data?.length ? sbn.data.length : null, 'Triagens calculadas']].map(([label, value, note]) => <div key={String(label)} className="rounded-xl bg-[#edf1e9] p-4"><p className="text-[9px] font-semibold tracking-wide text-muted uppercase">{label}</p><p className="mt-2 break-words font-display text-xl text-forest-950 sm:text-2xl">{value ?? 'Não disponível'}</p><p className="mt-1 text-[9px] text-muted">{note}</p></div>)}</div><div className="mt-5"><DataNotice>{localData?.population || localData?.area ? 'Os dados locais de população e área são apresentados separadamente abaixo. Indicadores e índice não cadastrados permanecem indisponíveis.' : municipality.data_availability.message}</DataNotice></div></section><LocalTerritoryPanel data={localData} loading={local.loading} error={local.error} onRetry={local.refresh} /><LocalSoilPanel key={ibgeId} ibgeId={ibgeId} available={localData?.soil_available === true} /><RiskZonesPanel key={ibgeId} ibgeId={ibgeId} /><AdaptationGuide /><section className="rounded-[22px] border border-line bg-surface p-6"><div className="flex items-center gap-2"><Leaf className="h-5 w-5 text-forest-700" /><h2 className="font-display text-[26px] text-forest-950">Soluções baseadas na natureza</h2></div>{sbn.loading ? <LoadingBlock /> : sbn.data?.length === 0 ? <div className="mt-4"><EmptyState title="Nenhuma triagem disponível" description="O mapa local é apenas visual. Ainda faltam camadas e dados validados para calcular uma triagem de SbN neste município." /></div> : <div className="mt-4 grid gap-3 md:grid-cols-2">{sbn.data?.map((item, index) => <div key={index} className="rounded-xl border border-line p-4 text-xs"><strong>{String(item.solution_type ?? item.type ?? 'Oportunidade SbN')}</strong><p className="mt-2 text-muted">Escore: {item.score == null ? 'Não disponível' : String(item.score)}</p></div>)}</div>}</section></div>
        <aside className="min-w-0 space-y-5"><section className="rounded-[22px] border border-line bg-surface p-6"><CalendarDays className="h-5 w-5 text-water" /><h2 className="mt-4 font-display text-[24px] text-forest-950">Cobertura temporal</h2><p className="mt-2 text-xs leading-5 text-muted">O catálogo territorial está disponível. Séries climáticas e ambientais serão exibidas apenas nos períodos efetivamente publicados pelas fontes.</p><div className="mt-4 rounded-xl bg-water-soft p-4 text-xs text-water">Dados territoriais IBGE · referência no registro oficial</div></section><section className="rounded-[22px] bg-[#e8eee2] p-6"><BookOpen className="h-5 w-5 text-forest-700" /><h2 className="mt-4 font-display text-[24px] text-forest-950">Leitura responsável</h2><p className="mt-2 text-xs leading-5 text-muted">Diagnósticos e oportunidades de SbN são instrumentos de triagem e pesquisa, não substituem projetos técnicos nem validação de campo.</p><Link to="/metodologia" className="mt-4 inline-flex min-h-10 items-center text-xs font-semibold text-forest-800 underline underline-offset-4">Ver metodologia completa</Link></section></aside>
      </div>}

      {tab === 'indicadores' && <section className="mt-5 rounded-[22px] border border-line bg-surface p-6"><div className="flex items-center gap-2"><Database className="h-5 w-5 text-forest-700" /><h2 className="font-display text-[27px] text-forest-950">Indicadores municipais</h2></div>{municipality.indicators.length === 0 ? <div className="mt-5"><EmptyState title="Nenhum indicador integrado" description="Temperatura, precipitação, população, cobertura vegetal, uso do solo e demais indicadores permanecem indisponíveis até a coleta e validação das fontes." /></div> : <div className="mt-5 overflow-x-auto"><table className="w-full min-w-[680px] text-left text-xs"><thead className="bg-[#edf1e9] text-[10px] text-muted uppercase"><tr><th className="p-3">Indicador</th><th className="p-3">Valor</th><th className="p-3">Ano</th><th className="p-3">Fonte</th></tr></thead><tbody className="divide-y divide-line">{municipality.indicators.map((indicator, index) => <tr key={index}><td className="p-3 font-medium">{String(indicator.name ?? indicator.code ?? 'Indicador')}</td><td className="p-3">{indicator.value == null ? 'Não disponível' : `${indicator.value} ${indicator.unit ?? ''}`}</td><td className="p-3">{indicator.reference_year ?? 'Não disponível'}</td><td className="p-3">{indicator.source_name ?? indicator.source_code ?? 'Não disponível'}</td></tr>)}</tbody></table></div>}</section>}

      {tab === 'eventos' && <section className="mt-5 rounded-[22px] border border-line bg-surface p-6"><div className="flex items-center gap-2"><CloudRain className="h-5 w-5 text-water" /><h2 className="font-display text-[27px] text-forest-950">Histórico de eventos extremos</h2></div><div className="mt-5"><EmptyState icon={<CloudRain className="h-5 w-5" />} title="Eventos ainda não integrados" description="Não há registros municipais validados de inundações, movimentos de massa, secas, ondas de calor ou queimadas. Isso não representa ausência de eventos." /></div></section>}

      {tab === 'fontes' && <section className="mt-5 rounded-[22px] border border-line bg-surface p-6"><h2 className="font-display text-[27px] text-forest-950">Fontes e rastreabilidade</h2><p className="mt-2 text-xs text-muted">Origem dos dados apresentados nesta ficha.</p><div className="mt-5 space-y-3">{municipality.sources.map((source) => <article key={source.code} className="flex flex-col justify-between gap-3 rounded-xl border border-line p-4 sm:flex-row sm:items-center"><div><p className="text-sm font-semibold text-forest-950">{source.name}</p><p className="mt-1 text-[10px] tracking-wide text-muted uppercase">{source.code}</p></div>{source.url && <a href={source.url} target="_blank" rel="noreferrer" className="inline-flex min-h-10 items-center text-xs font-semibold text-water underline underline-offset-4">Acessar fonte oficial</a>}</article>)}</div><div className="mt-5"><DataNotice>Cada indicador armazena fonte, data de coleta, período de referência e versão metodológica quando persistido no banco geográfico.</DataNotice></div></section>}
    </div>
  )
}
