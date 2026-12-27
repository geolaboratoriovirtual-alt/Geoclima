import { useEffect, useState } from 'react'
import { ArrowRight, CloudRain, CloudSun, ExternalLink, ThermometerSun } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DataNotice, ErrorBlock } from '@/components/Feedback'
import { api } from '@/lib/api'

export type ClimatePeriod = '2021-2040' | '2041-2060' | '2061-2080'
export type ClimateScenario = 'ssp126' | 'ssp245'
export type Spread = { minimum: number; maximum: number; agreement: 'increase' | 'decrease' | 'divergent' }
export const PERIODS: Array<{ value: ClimatePeriod; label: string }> = [{ value: '2021-2040', label: 'Curto prazo · 2021–2040' }, { value: '2041-2060', label: 'Médio prazo · 2041–2060' }, { value: '2061-2080', label: 'Longo prazo · 2061–2080' }]
export const SCENARIOS: Array<{ value: ClimateScenario; label: string; detail: string }> = [{ value: 'ssp126', label: 'SSP1-2.6', detail: 'Emissões mais baixas' }, { value: 'ssp245', label: 'SSP2-4.5', detail: 'Emissões intermediárias' }]

export type Projection = {
  ibge_id: string
  location: { latitude: number; longitude: number; method: string }
  source: { historical_period: string; future_period: string; model: string; models: string[]; scenario: string; resolution: string; url: string; source_modified_at: string; retrieved_at: string; methodology_version: string; integrity: string; files: Array<{ file: string; sha256: string; source_url: string; source_modified_at: string; retrieved_at: string }> }
  temperature: { baseline_c: number; projected_c: number; change_c: number }
  precipitation: { baseline_mm_year: number; projected_mm_year: number; change_mm_year: number }
  members: Array<{ model: string; temperature_c: number; precipitation_mm_year: number; temperature_change_c: number; precipitation_change_mm_year: number }>
  uncertainty: { model_count: number; method: string; temperature_change_c: Spread; precipitation_change_mm_year: Spread }
  notice: string
}

const number = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
const difference = (value: number) => `${value > 0 ? '+' : ''}${number(value)}`
const coordinate = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 4 }).format(value)

export function ClimateProjectionPanel({ ibgeId, municipalityName, pilotFallback = false }: { ibgeId: string; municipalityName: string; pilotFallback?: boolean }) {
  const [projection, setProjection] = useState<Projection | null>(null)
  const [period, setPeriod] = useState<ClimatePeriod>('2061-2080')
  const [scenario, setScenario] = useState<ClimateScenario>('ssp245')
  const [chartVariable, setChartVariable] = useState<'temperature' | 'precipitation'>('temperature')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setError('')
    setProjection(null)
    setLoading(true)
    api<Projection>(`/climate/municipalities/${ibgeId}/projection?period=${period}&scenario=${scenario}`, { signal: controller.signal })
      .then((result) => { if (!controller.signal.aborted) setProjection(result) })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(`${pilotFallback ? 'O piloto NASA ainda não está disponível para este município. Fonte alternativa: ' : ''}${reason instanceof Error ? reason.message : 'Não foi possível obter a projeção.'}`) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [ibgeId, period, scenario, attempt, pilotFallback])

  return <section aria-label="Situação para os próximos anos" className="overflow-hidden rounded-[24px] border border-[#c5dcd8] bg-surface shadow-[0_8px_28px_rgba(33,81,78,.07)]">
    <div className="bg-[#e7f1e8] p-6 sm:p-8">
      <div className="flex items-center gap-3"><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-white text-forest-800"><CloudSun className="h-6 w-6" /></span><p className="text-xs font-bold tracking-[.12em] text-forest-800 uppercase">Projeção climática · {municipalityName}</p></div>
      <h2 className="mt-5 max-w-2xl font-display text-[34px] leading-[1.1] text-forest-950 sm:text-[42px]">Como o clima pode mudar nesta cidade?</h2>
      <p className="mt-4 max-w-2xl text-base leading-7 text-forest-900">Compare a referência histórica com uma possibilidade para o futuro. Selecione o período para explorar o cenário.</p>
      <fieldset className="mt-6"><legend className="text-base font-bold text-forest-900">Escolha o período da projeção</legend><div className="mt-3 flex flex-wrap gap-2">{PERIODS.map((option) => <button key={option.value} type="button" aria-pressed={period === option.value} onClick={() => { if (period !== option.value) { setPeriod(option.value); setProjection(null); setError(''); setLoading(true) } }} className={`min-h-11 rounded-full border px-5 text-base font-bold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest-900 ${period === option.value ? 'border-forest-900 bg-forest-900 text-white' : 'border-[#b7cbbb] bg-white text-forest-900 hover:bg-moss-100'}`}>{option.label}</button>)}</div><p className="mt-3 text-sm leading-6 text-forest-900">Cada opção representa uma média de 20 anos.</p></fieldset>
      <fieldset className="mt-5"><legend className="text-base font-bold text-forest-900">Escolha o cenário de emissões</legend><div className="mt-3 grid gap-3 sm:grid-cols-2">{SCENARIOS.map((option) => <button key={option.value} type="button" aria-pressed={scenario === option.value} onClick={() => { if (scenario !== option.value) { setScenario(option.value); setProjection(null); setError(''); setLoading(true) } }} className={`min-h-16 rounded-xl border p-4 text-left transition ${scenario === option.value ? 'border-forest-800 bg-white ring-2 ring-forest-800' : 'border-[#b7cbbb] bg-white/60 hover:bg-white'}`}><strong className="text-base text-forest-950">{option.label}</strong><span className="mt-1 block text-sm text-forest-800">{option.detail}</span></button>)}</div></fieldset>
      <p className="mt-4 rounded-xl bg-white/80 p-4 text-base leading-7 text-forest-900"><strong>Como interpretar:</strong> são projeções de três modelos, não previsão do tempo nem alerta. A faixa entre modelos mostra divergência, não probabilidade.</p>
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
            <p className="mt-2 text-base leading-6 text-[#755344]">Projeção do modelo {projection.source.model}.</p>
            <dl className="mt-6 space-y-4 border-t border-[#f0cbb6] pt-5">
              <div><dt className="flex items-center gap-2 text-sm font-semibold text-[#755344]"><ThermometerSun className="h-4 w-4" />Temperatura média anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(projection.temperature.projected_c)} °C</dd></div>
              <div><dt className="flex items-center gap-2 text-sm font-semibold text-[#755344]"><CloudRain className="h-4 w-4" />Precipitação anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(projection.precipitation.projected_mm_year)} <span className="text-lg">mm/ano</span></dd></div>
            </dl>
          </article>
        </div>
        <section aria-label="Gráfico comparativo dos modelos climáticos" className="min-w-0 rounded-2xl border border-[#c5dcd8] bg-white p-5 sm:p-6">
          <div className="flex flex-wrap items-end justify-between gap-3"><div><h3 className="text-lg font-bold text-forest-950">Referência histórica e modelos futuros</h3><p className="mt-1 text-sm leading-6 text-muted">Uma média histórica comparada às médias projetadas, não uma série ano a ano.</p></div><label className="text-sm font-bold text-forest-900">Indicador<select value={chartVariable} onChange={(event) => setChartVariable(event.target.value as 'temperature' | 'precipitation')} className="ml-2 min-h-11 rounded-xl border border-line bg-white px-3"><option value="temperature">Temperatura</option><option value="precipitation">Precipitação</option></select></label></div>
          <div className="mt-5 h-72 w-full" role="img" aria-label={`Referência histórica e valores dos três modelos para ${chartVariable === 'temperature' ? 'temperatura em graus Celsius' : 'precipitação em milímetros por ano'}. Os valores também estão disponíveis nos cartões e na tabela abaixo.`}><ResponsiveContainer width="100%" height="100%"><BarChart data={[{ name: 'Histórico', value: chartVariable === 'temperature' ? projection.temperature.baseline_c : projection.precipitation.baseline_mm_year }, ...projection.members.map((member) => ({ name: member.model, value: chartVariable === 'temperature' ? member.temperature_c : member.precipitation_mm_year }))]} margin={{ top: 5, right: 10, left: 5, bottom: 35 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 11 }} angle={-12} textAnchor="end" interval={0} /><YAxis width={55} domain={['auto', 'auto']} tick={{ fontSize: 11 }} /><Tooltip formatter={(value) => typeof value === 'number' ? `${number(value)} ${chartVariable === 'temperature' ? '°C' : 'mm/ano'}` : 'Não disponível'} /><Bar dataKey="value" name={chartVariable === 'temperature' ? 'Temperatura' : 'Precipitação'} fill="#3f806d" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div>
          <p className="mt-2 text-sm leading-6 text-muted">Eixo vertical: {chartVariable === 'temperature' ? '°C' : 'mm/ano'}. A faixa abaixo representa o mínimo e o máximo dos três modelos, não uma probabilidade.</p>
          <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm"><caption className="sr-only">Valores do gráfico por modelo</caption><thead><tr><th className="p-2">Referência ou modelo</th><th className="p-2">Valor ({chartVariable === 'temperature' ? '°C' : 'mm/ano'})</th></tr></thead><tbody><tr className="border-t border-line"><th className="p-2">Histórico {projection.source.historical_period}</th><td className="p-2">{number(chartVariable === 'temperature' ? projection.temperature.baseline_c : projection.precipitation.baseline_mm_year)}</td></tr>{projection.members.map((member) => <tr className="border-t border-line" key={member.model}><th className="p-2">{member.model}</th><td className="p-2">{number(chartVariable === 'temperature' ? member.temperature_c : member.precipitation_mm_year)}</td></tr>)}</tbody></table></div>
        </section>
        <section aria-label="Comparação entre modelos" className="rounded-2xl border border-[#c5dcd8] bg-[#f6faf6] p-5 sm:p-6">
          <h3 className="text-lg font-bold text-forest-950">Três modelos: onde concordam e onde divergem</h3>
          <p className="mt-2 text-sm leading-6 text-forest-900">Diferença para a referência histórica, no cenário {projection.source.scenario}. Os modelos têm o mesmo peso; nenhum é apresentado como o mais provável.</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-3">{projection.members.map((member) => <article key={member.model} className="rounded-xl border border-line bg-white p-4"><h4 className="text-sm font-bold text-forest-950">{member.model}</h4><dl className="mt-3 space-y-2 text-sm leading-6 text-forest-900"><div><dt>Temperatura</dt><dd className="font-bold">{difference(member.temperature_change_c)} °C</dd></div><div><dt>Precipitação</dt><dd className="font-bold">{difference(member.precipitation_change_mm_year)} mm/ano</dd></div></dl></article>)}</div>
          <div className="mt-4 rounded-xl bg-white p-4 text-base leading-7 text-forest-950"><p><strong>Temperatura: {projection.uncertainty.temperature_change_c.agreement === 'increase' ? 'todos indicam aumento' : projection.uncertainty.temperature_change_c.agreement === 'decrease' ? 'todos indicam redução' : 'os sinais divergem'}.</strong> Faixa de {difference(projection.uncertainty.temperature_change_c.minimum)} a {difference(projection.uncertainty.temperature_change_c.maximum)} °C.</p><p className="mt-2"><strong>Precipitação: {projection.uncertainty.precipitation_change_mm_year.agreement === 'increase' ? 'todos indicam aumento' : projection.uncertainty.precipitation_change_mm_year.agreement === 'decrease' ? 'todos indicam redução' : 'os sinais divergem'}.</strong> Faixa de {difference(projection.uncertainty.precipitation_change_mm_year.minimum)} a {difference(projection.uncertainty.precipitation_change_mm_year.maximum)} mm/ano.</p><p className="mt-2 text-sm leading-6 text-forest-800">{projection.uncertainty.method}</p></div>
        </section>
        <div className="rounded-2xl bg-forest-950 p-5 text-white sm:p-6"><h3 className="flex items-center gap-2 text-lg font-bold"><ArrowRight className="h-5 w-5 text-moss-300" />O que muda na comparação?</h3><p className="mt-3 text-base leading-7 text-white/90">A temperatura média anual apresenta diferença de <strong className="text-white">{difference(projection.temperature.change_c)} °C</strong> e a precipitação anual de <strong className="text-white">{difference(projection.precipitation.change_mm_year)} mm/ano</strong>, em relação a {projection.source.historical_period}.</p><p className="mt-3 text-sm leading-6 text-white/75">Sinal positivo indica aumento; negativo indica redução. O período futuro representa uma média de 20 anos, não uma previsão para um ano específico.</p></div>
        <div className="rounded-xl border border-[#e5d2aa] bg-[#fff9e9] p-4 text-base leading-7 text-[#654a22]"><strong>Condições atuais:</strong> ainda não há observações recentes integradas para esta comparação. A referência {projection.source.historical_period} é histórica e não deve ser apresentada como o clima de hoje.</div>
        <p className="text-sm leading-6 text-forest-900"><strong>Fonte e cenário:</strong> WorldClim 2.1 / CMIP6 · 3 modelos · {projection.source.scenario} · resolução de {projection.source.resolution}.</p>
        <DataNotice tone="warning">{projection.notice}</DataNotice>
        <details className="rounded-xl border border-line bg-[#f7faf5] p-4"><summary className="cursor-pointer text-sm font-bold text-forest-950">Fontes, datas e verificação dos arquivos</summary><div className="mt-3 space-y-3 text-sm leading-6 text-forest-900"><p>Atualização dos arquivos na fonte: {projection.source.source_modified_at.split('-').reverse().join('/')} · cópia local mais recente: {new Date(projection.source.retrieved_at).toLocaleDateString('pt-BR')} · método {projection.source.methodology_version}.</p><p>{projection.source.integrity}</p>{projection.source.files.map((file) => <p key={file.file} className="break-words border-t border-line pt-3"><strong>{file.file}</strong><br />SHA-256: <span className="break-all font-mono text-xs">{file.sha256}</span></p>)}</div></details>
        <p className="text-sm leading-6 text-muted"><strong>Validação científica: não concluída.</strong> Belo Horizonte é o município-piloto para conferência técnica; comparação com estações meteorológicas, vistoria e revisão por especialistas continuam pendentes. Veja o registro na metodologia.</p>
        <p className="text-sm leading-6 text-muted">{projection.location.method} Coordenadas: {coordinate(projection.location.latitude)}°, {coordinate(projection.location.longitude)}°. Dados WorldClim disponíveis para uso acadêmico e não comercial; redistribuição ou uso comercial requer autorização.</p>
        <a href={projection.source.url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-water underline underline-offset-4">Consultar a fonte e a metodologia <ExternalLink className="h-4 w-4" /></a>
      </div>}
    </div>
  </section>
}
