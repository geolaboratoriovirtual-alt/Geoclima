import { useEffect, useState } from 'react'
import { ArrowRight, CloudRain, LoaderCircle, MapPin, ThermometerSun } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Projection } from '@/components/ClimateProjectionPanel'
import { api } from '@/lib/api'
import type { Municipality } from '@/types'

const format = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
const difference = (value: number) => `${value > 0 ? '+' : ''}${format(value)}`

export function ClimateMapSummary({ municipality }: { municipality: Municipality | null }) {
  const [projection, setProjection] = useState<Projection | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!municipality) return
    const controller = new AbortController()
    setProjection(null)
    setError('')
    setLoading(true)
    api<Projection>(`/climate/municipalities/${municipality.ibge_id}/projection?period=2061-2080`, { signal: controller.signal })
      .then((result) => { if (!controller.signal.aborted) setProjection(result) })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Não foi possível consultar o cenário.') })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [municipality, attempt])

  if (!municipality) return <section aria-label="Cenário climático no mapa" className="flex h-full flex-col rounded-[20px] bg-[#173f35] p-6 text-white sm:p-7">
    <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#d4e6a8] text-forest-950"><MapPin className="h-5 w-5" /></span>
    <p className="mt-6 text-[10px] font-bold tracking-[.16em] text-[#cde3ad] uppercase">Seu ponto de partida</p>
    <h2 className="mt-3 font-display text-[31px] leading-[1.05]">Cada cidade tem uma história climática.</h2>
    <p className="mt-4 text-sm leading-6 text-white/75">Pesquise pelo nome ou selecione um estado e depois um município no mapa para explorar um cenário futuro.</p>
    <div className="mt-auto pt-6"><div className="border-t border-white/20 pt-4 text-xs leading-5 text-white/65">Um modelo climático · SSP2-4.5<br />Temperatura e precipitação anuais</div></div>
  </section>

  return <section aria-label="Cenário climático no mapa" className="flex h-full flex-col rounded-[20px] bg-white p-5 shadow-[0_6px_28px_rgba(19,54,42,.09)] sm:p-6" aria-live="polite">
    <p className="text-[10px] font-bold tracking-[.15em] text-[#397c66] uppercase">Município selecionado</p>
    <h2 className="mt-2 font-display text-[31px] leading-tight text-forest-950">{municipality.name}<span className="text-[#769b62]"> / {municipality.state}</span></h2>
    <p className="mt-1 text-sm leading-6 text-forest-800">IBGE {municipality.ibge_id} · Projeção 2061–2080</p>
    {loading && <p role="status" className="mt-6 flex items-center gap-2 rounded-xl bg-moss-100 p-4 text-sm text-forest-900"><LoaderCircle className="h-4 w-4 animate-spin" />Consultando cenário…</p>}
    {error && <div role="alert" className="mt-6 rounded-xl bg-[#fff1e6] p-4 text-sm leading-6 text-[#7c4329]"><p>{error}</p><button onClick={() => setAttempt((value) => value + 1)} className="mt-3 min-h-10 rounded-full bg-forest-900 px-4 text-xs font-bold text-white">Tentar novamente</button></div>}
    {projection && <div className="mt-5 space-y-3">
      <div className="rounded-2xl bg-[#fff0e3] p-4"><p className="flex items-center gap-2 text-xs font-bold text-[#8b4b31]"><ThermometerSun className="h-4 w-4" />Temperatura média anual</p><p className="mt-2 font-display text-[35px] leading-none text-[#9f5138]">{difference(projection.temperature.change_c)} °C</p><p className="mt-3 text-sm leading-6 text-[#68483c]">Referência {projection.source.historical_period}: <strong>{format(projection.temperature.baseline_c)} °C</strong><br />Projeção {projection.source.future_period}: <strong>{format(projection.temperature.projected_c)} °C</strong></p></div>
      <div className="rounded-2xl bg-[#e5f2f3] p-4"><p className="flex items-center gap-2 text-xs font-bold text-[#376c78]"><CloudRain className="h-4 w-4" />Precipitação anual</p><p className="mt-2 font-display text-[30px] leading-none text-[#316d7b]">{difference(projection.precipitation.change_mm_year)} <span className="text-base">mm/ano</span></p><p className="mt-3 text-sm leading-6 text-[#345c61]">Referência {projection.source.historical_period}: <strong>{format(projection.precipitation.baseline_mm_year)} mm/ano</strong><br />Projeção {projection.source.future_period}: <strong>{format(projection.precipitation.projected_mm_year)} mm/ano</strong></p></div>
      <p className="text-sm leading-6 text-forest-800">A referência é histórica, não representa necessariamente o clima atual. Uma célula, um modelo ({projection.source.model}) e um cenário ({projection.source.scenario}); não é alerta nem previsão de extremos.</p>
    </div>}
    <div className="mt-auto pt-5"><Link to={`/municipio/${municipality.ibge_id}`} className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-full bg-forest-900 px-4 text-sm font-bold text-white hover:bg-forest-800">Abrir ficha e metodologia <ArrowRight className="h-4 w-4" /></Link></div>
  </section>
}
