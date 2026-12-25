import { useEffect, useState } from 'react'
import { ArrowRight, CloudRain, CloudSun, ExternalLink, ThermometerSun } from 'lucide-react'
import { DataNotice, ErrorBlock } from '@/components/Feedback'
import { api } from '@/lib/api'

export type Projection = {
  ibge_id: string
  location: { latitude: number; longitude: number; method: string }
  source: { historical_period: string; future_period: string; model: string; scenario: string; resolution: string; url: string }
  temperature: { baseline_c: number; projected_c: number; change_c: number }
  precipitation: { baseline_mm_year: number; projected_mm_year: number; change_mm_year: number }
  notice: string
}

const number = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
const difference = (value: number) => `${value > 0 ? '+' : ''}${number(value)}`
const coordinate = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 4 }).format(value)

export function ClimateProjectionPanel({ ibgeId, municipalityName }: { ibgeId: string; municipalityName: string }) {
  const [projection, setProjection] = useState<Projection | null>(null)
  const [period, setPeriod] = useState<'2041-2060' | '2061-2080'>('2061-2080')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setError('')
    setProjection(null)
    setLoading(true)
    api<Projection>(`/climate/municipalities/${ibgeId}/projection?period=${period}`, { signal: controller.signal })
      .then((result) => { if (!controller.signal.aborted) setProjection(result) })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Não foi possível obter a projeção.') })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [ibgeId, period, attempt])

  return <section aria-label="Situação para os próximos anos" className="overflow-hidden rounded-[24px] border border-[#c5dcd8] bg-surface shadow-[0_8px_28px_rgba(33,81,78,.07)]">
    <div className="bg-[#e7f1e8] p-6 sm:p-8">
      <div className="flex items-center gap-3"><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-white text-forest-800"><CloudSun className="h-6 w-6" /></span><p className="text-xs font-bold tracking-[.12em] text-forest-800 uppercase">Clima e território · {municipalityName}</p></div>
      <h2 className="mt-5 max-w-2xl font-display text-[34px] leading-[1.1] text-forest-950 sm:text-[42px]">Como o clima pode mudar nesta cidade?</h2>
      <p className="mt-4 max-w-2xl text-base leading-7 text-forest-900">Compare a referência histórica com uma possibilidade para o futuro. Selecione o período para explorar o cenário.</p>
      <fieldset className="mt-6"><legend className="text-sm font-bold text-forest-900">Período da projeção</legend><div className="mt-3 flex flex-wrap gap-2">{(['2061-2080', '2041-2060'] as const).map((option) => <button key={option} type="button" disabled={loading} aria-pressed={period === option} onClick={() => { setPeriod(option); setProjection(null); setError('') }} className={`min-h-11 rounded-full border px-5 text-sm font-bold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest-900 disabled:opacity-60 ${period === option ? 'border-forest-900 bg-forest-900 text-white' : 'border-[#b7cbbb] bg-white text-forest-900 hover:bg-moss-100'}`}>{option.replace('-', '–')}</button>)}</div></fieldset>
    </div>
    <div className="p-5 sm:p-8" aria-live="polite">
      {loading && <p role="status" className="rounded-xl bg-water-soft px-5 py-4 text-base text-water">Consultando projeção climática para este município…</p>}
      {error && <ErrorBlock message={error} onRetry={() => setAttempt((current) => current + 1)} />}
      {projection && <div className="space-y-5">
        <div className="grid gap-4 md:grid-cols-2">
          <article className="rounded-2xl border border-[#c5dedb] bg-[#eff8f7] p-5 sm:p-6">
            <p className="text-sm font-bold tracking-wide text-[#286a71] uppercase">Referência histórica</p>
            <h3 className="mt-2 font-display text-[29px] leading-tight text-forest-950">{projection.source.historical_period}</h3>
            <p className="mt-2 text-base leading-6 text-[#345b5b]">Médias da célula climática de referência.</p>
            <dl className="mt-6 space-y-4 border-t border-[#c5dedb] pt-5">
              <div><dt className="flex items-center gap-2 text-sm font-semibold text-[#345b5b]"><ThermometerSun className="h-4 w-4" />Temperatura média anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(projection.temperature.baseline_c)} °C</dd></div>
              <div><dt className="flex items-center gap-2 text-sm font-semibold text-[#345b5b]"><CloudRain className="h-4 w-4" />Precipitação anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(projection.precipitation.baseline_mm_year)} <span className="text-lg">mm/ano</span></dd></div>
            </dl>
          </article>
          <article className="rounded-2xl border border-[#f0cbb6] bg-[#fff2e9] p-5 sm:p-6">
            <p className="text-sm font-bold tracking-wide text-[#9a5134] uppercase">Cenário futuro</p>
            <h3 className="mt-2 font-display text-[29px] leading-tight text-forest-950">{projection.source.future_period}</h3>
            <p className="mt-2 text-base leading-6 text-[#755344]">Uma projeção para o mesmo local.</p>
            <dl className="mt-6 space-y-4 border-t border-[#f0cbb6] pt-5">
              <div><dt className="flex items-center gap-2 text-sm font-semibold text-[#755344]"><ThermometerSun className="h-4 w-4" />Temperatura média anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(projection.temperature.projected_c)} °C</dd></div>
              <div><dt className="flex items-center gap-2 text-sm font-semibold text-[#755344]"><CloudRain className="h-4 w-4" />Precipitação anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(projection.precipitation.projected_mm_year)} <span className="text-lg">mm/ano</span></dd></div>
            </dl>
          </article>
        </div>
        <div className="rounded-2xl bg-forest-950 p-5 text-white sm:p-6"><h3 className="flex items-center gap-2 text-lg font-bold"><ArrowRight className="h-5 w-5 text-moss-300" />O que muda na comparação?</h3><p className="mt-3 text-base leading-7 text-white/90">A temperatura média anual apresenta diferença de <strong className="text-white">{difference(projection.temperature.change_c)} °C</strong> e a precipitação anual de <strong className="text-white">{difference(projection.precipitation.change_mm_year)} mm/ano</strong>, em relação a {projection.source.historical_period}.</p><p className="mt-3 text-sm leading-6 text-white/75">Sinal positivo indica aumento; negativo indica redução. O período futuro representa uma média de 20 anos, não uma previsão para um ano específico.</p></div>
        <div className="rounded-xl border border-[#e5d2aa] bg-[#fff9e9] p-4 text-base leading-7 text-[#654a22]"><strong>Condições atuais:</strong> ainda não há observações recentes integradas para esta comparação. A referência {projection.source.historical_period} é histórica e não deve ser apresentada como o clima de hoje.</div>
        <p className="text-sm leading-6 text-forest-900"><strong>Fonte e cenário:</strong> WorldClim 2.1 / CMIP6 · {projection.source.model} · {projection.source.scenario} · resolução de {projection.source.resolution}.</p>
        <DataNotice tone="warning">{projection.notice} A avaliação de múltiplos modelos ainda não está implementada; a busca de cidades candidatas é experimental.</DataNotice>
        <p className="text-sm leading-6 text-muted">{projection.location.method} Coordenadas: {coordinate(projection.location.latitude)}°, {coordinate(projection.location.longitude)}°. Dados WorldClim disponíveis para uso acadêmico e não comercial; redistribuição ou uso comercial requer autorização.</p>
        <a href={projection.source.url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-water underline underline-offset-4">Consultar a fonte e a metodologia <ExternalLink className="h-4 w-4" /></a>
      </div>}
    </div>
  </section>
}
