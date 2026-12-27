import { useEffect, useState } from 'react'
import { ArrowRight, CloudRain, LoaderCircle, MapPin, ThermometerSun } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PERIODS, SCENARIOS } from '@/components/ClimateProjectionPanel'
import type { ClimatePeriod, ClimateScenario, Projection } from '@/components/ClimateProjectionPanel'
import type { NasaProjection } from '@/components/NasaProjectionPanel'
import { api, ApiError } from '@/lib/api'
import type { Municipality } from '@/types'

const format = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
const difference = (value: number) => `${value > 0 ? '+' : ''}${format(value)}`

export function ClimateMapSummary({ municipality, indicator }: { municipality: Municipality | null; indicator: 'temperature' | 'precipitation' }) {
  const [projection, setProjection] = useState<Projection | null>(null)
  const [nasaProjection, setNasaProjection] = useState<NasaProjection | null>(null)
  const [period, setPeriod] = useState<ClimatePeriod>('2061-2080')
  const [scenario, setScenario] = useState<ClimateScenario>('ssp245')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!municipality) return
    const controller = new AbortController()
    setProjection(null)
    setNasaProjection(null)
    setError('')
    setLoading(true)
    api<NasaProjection>(`/climate/municipalities/${municipality.ibge_id}/nasa-projection`, { signal: controller.signal })
      .then((result) => { if (!controller.signal.aborted) setNasaProjection(result) })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return
        if (!(reason instanceof ApiError) || (reason.status !== 404 && reason.status !== 409)) throw reason
        return api<Projection>(`/climate/municipalities/${municipality.ibge_id}/projection?period=${period}&scenario=${scenario}`, { signal: controller.signal })
          .then((result) => { if (!controller.signal.aborted) setProjection(result) })
      })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Não foi possível consultar o cenário.') })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [municipality, period, scenario, attempt])

  if (!municipality) return <section aria-label="Cenário climático no mapa" className="flex h-full flex-col rounded-[20px] bg-[#173f35] p-6 text-white sm:p-7">
    <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#d4e6a8] text-forest-950"><MapPin className="h-5 w-5" /></span>
    <p className="mt-6 text-[10px] font-bold tracking-[.16em] text-[#cde3ad] uppercase">Seu ponto de partida</p>
    <h2 className="mt-3 font-display text-[31px] leading-[1.05]">Cada cidade tem uma história climática.</h2>
    <p className="mt-4 text-base leading-7 text-white/85">Pesquise pelo nome ou selecione um estado e depois um município no mapa para explorar um cenário futuro.</p><p className="mt-4 rounded-xl bg-white/10 px-4 py-3 text-sm leading-6 text-white/90">Pergunta selecionada: <strong>{indicator === 'temperature' ? 'como pode mudar a temperatura?' : 'como pode mudar a chuva?'}</strong></p>
    <div className="mt-auto pt-6"><div className="border-t border-white/20 pt-4 text-sm leading-6 text-white/80">3 modelos · cenário selecionado<br />Temperatura e precipitação anuais</div></div>
  </section>

  if (nasaProjection) return <section aria-label="Cenário climático no mapa" className="flex h-full flex-col rounded-[20px] bg-white p-5 shadow-[0_6px_28px_rgba(19,54,42,.09)] sm:p-6">
    <p className="text-[10px] font-bold tracking-[.15em] text-[#397c66] uppercase">Município selecionado · NASA</p>
    <h2 className="mt-2 font-display text-[31px] leading-tight text-forest-950">{municipality.name}<span className="text-[#769b62]"> / {municipality.state}</span></h2>
    <p className="mt-2 text-sm leading-6 text-forest-800">Cenário SSP2-4.5 · 2041–2060. Média de três modelos, comparada à referência histórica simulada de 1995–2014.</p>
    <div className="mt-4 space-y-3"><div className={`rounded-2xl bg-[#fff0e3] p-4 ${indicator === 'temperature' ? 'ring-2 ring-[#b86f4e]' : ''}`}><p className="flex items-center gap-2 text-xs font-bold text-[#8b4b31]"><ThermometerSun className="h-4 w-4" />Temperatura média anual projetada</p><p className="mt-2 font-display text-[35px] leading-none text-[#9f5138]">{format(nasaProjection.average.projected_temperature_c)} °C</p><p className="mt-2 text-sm text-[#68483c]">Diferença média: {difference(nasaProjection.average.temperature_change_c)} °C</p></div><div className={`rounded-2xl bg-[#e5f2f3] p-4 ${indicator === 'precipitation' ? 'ring-2 ring-[#51808a]' : ''}`}><p className="flex items-center gap-2 text-xs font-bold text-[#376c78]"><CloudRain className="h-4 w-4" />Precipitação anual projetada</p><p className="mt-2 font-display text-[30px] leading-none text-[#316d7b]">{format(nasaProjection.average.projected_precipitation_mm_year)} <span className="text-base">mm/ano</span></p><p className="mt-2 text-sm text-[#345c61]">Diferença média: {difference(nasaProjection.average.precipitation_change_mm_year)} mm/ano</p></div></div>
    <p className="mt-4 text-sm leading-6 text-forest-800">Projeção exploratória para uma célula climática, não uma previsão do tempo nem a média espacial do município. A referência é simulada, não observada. A validação com observações locais e especialistas ainda está pendente.</p>
    <div className="mt-auto pt-5"><Link to={`/municipio/${municipality.ibge_id}`} className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-full bg-forest-900 px-4 text-sm font-bold text-white hover:bg-forest-800">Abrir ficha e metodologia <ArrowRight className="h-4 w-4" /></Link></div>
  </section>

  return <section aria-label="Cenário climático no mapa" className="flex h-full flex-col rounded-[20px] bg-white p-5 shadow-[0_6px_28px_rgba(19,54,42,.09)] sm:p-6" aria-live="polite">
    <p className="text-[10px] font-bold tracking-[.15em] text-[#397c66] uppercase">Município selecionado</p>
    <h2 className="mt-2 font-display text-[31px] leading-tight text-forest-950">{municipality.name}<span className="text-[#769b62]"> / {municipality.state}</span></h2>
    <p className="mt-1 text-sm leading-6 text-forest-800">IBGE {municipality.ibge_id}</p>
    <label className="mt-4 block text-sm font-bold text-forest-900">Período da projeção<select value={period} onChange={(event) => { setProjection(null); setError(''); setLoading(true); setPeriod(event.target.value as ClimatePeriod) }} className="mt-2 block min-h-11 w-full rounded-xl border border-[#b7cbbb] bg-white px-3 text-base font-medium text-forest-900">{PERIODS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
    <label className="mt-3 block text-sm font-bold text-forest-900">Cenário de emissões<select value={scenario} onChange={(event) => { setProjection(null); setError(''); setLoading(true); setScenario(event.target.value as ClimateScenario) }} className="mt-2 block min-h-11 w-full rounded-xl border border-[#b7cbbb] bg-white px-3 text-base font-medium text-forest-900">{SCENARIOS.map((option) => <option key={option.value} value={option.value}>{option.label} · {option.detail}</option>)}</select></label>
    <p className="mt-2 text-sm leading-6 text-forest-800">Médias de 20 anos; não são previsão do tempo. Na ficha, escolha o período novamente.</p>
    {loading && <p role="status" className="mt-6 flex items-center gap-2 rounded-xl bg-moss-100 p-4 text-sm text-forest-900"><LoaderCircle className="h-4 w-4 animate-spin" />Consultando cenário…</p>}
    {error && <div role="alert" className="mt-6 rounded-xl bg-[#fff1e6] p-4 text-sm leading-6 text-[#7c4329]"><p>{error}</p><button onClick={() => setAttempt((value) => value + 1)} className="mt-3 min-h-10 rounded-full bg-forest-900 px-4 text-xs font-bold text-white">Tentar novamente</button></div>}
    <p className="mt-4 text-sm leading-6 text-forest-800">Indicador em destaque: <strong>{indicator === 'temperature' ? 'temperatura média anual' : 'precipitação anual'}</strong>.</p>
    {projection && <div className="mt-4 flex flex-col gap-3">
      <div className={`rounded-2xl bg-[#fff0e3] p-4 ${indicator === 'temperature' ? 'order-1 ring-2 ring-[#b86f4e]' : 'order-2'}`}><p className="flex items-center gap-2 text-xs font-bold text-[#8b4b31]"><ThermometerSun className="h-4 w-4" />Temperatura média anual</p><p className="mt-2 font-display text-[35px] leading-none text-[#9f5138]">{difference(projection.temperature.change_c)} °C</p><p className="mt-3 text-sm leading-6 text-[#68483c]">Referência {projection.source.historical_period}: <strong>{format(projection.temperature.baseline_c)} °C</strong><br />Projeção {projection.source.future_period}: <strong>{format(projection.temperature.projected_c)} °C</strong></p></div>
      <div className={`rounded-2xl bg-[#e5f2f3] p-4 ${indicator === 'precipitation' ? 'order-1 ring-2 ring-[#51808a]' : 'order-2'}`}><p className="flex items-center gap-2 text-xs font-bold text-[#376c78]"><CloudRain className="h-4 w-4" />Precipitação anual</p><p className="mt-2 font-display text-[30px] leading-none text-[#316d7b]">{difference(projection.precipitation.change_mm_year)} <span className="text-base">mm/ano</span></p><p className="mt-3 text-sm leading-6 text-[#345c61]">Referência {projection.source.historical_period}: <strong>{format(projection.precipitation.baseline_mm_year)} mm/ano</strong><br />Projeção {projection.source.future_period}: <strong>{format(projection.precipitation.projected_mm_year)} mm/ano</strong></p></div>
      <p className="order-3 rounded-xl bg-[#edf5e7] p-3 text-sm leading-6 text-forest-900"><strong>Faixa entre 3 modelos ({projection.source.scenario})</strong><br />Temperatura: {difference(projection.uncertainty.temperature_change_c.minimum)} a {difference(projection.uncertainty.temperature_change_c.maximum)} °C.<br />Precipitação: {difference(projection.uncertainty.precipitation_change_mm_year.minimum)} a {difference(projection.uncertainty.precipitation_change_mm_year.maximum)} mm/ano.</p>
      <p className="order-4 text-base leading-7 text-forest-800">Acima: detalhe do modelo {projection.source.model}. A faixa não é intervalo de confiança. A referência é histórica; não é alerta nem previsão de extremos.</p>
    </div>}
    <div className="mt-auto pt-5"><Link to={`/municipio/${municipality.ibge_id}`} className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-full bg-forest-900 px-4 text-sm font-bold text-white hover:bg-forest-800">Abrir ficha e metodologia <ArrowRight className="h-4 w-4" /></Link></div>
  </section>
}
