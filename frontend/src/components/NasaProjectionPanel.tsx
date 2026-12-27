import { useEffect, useState } from 'react'
import { CloudRain, CloudSun, ExternalLink, ThermometerSun } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DataNotice, ErrorBlock } from '@/components/Feedback'
import { api, ApiError } from '@/lib/api'

export type NasaProjection = {
  ibge_id: string
  location: { latitude: number; longitude: number; method: string }
  source: { source: string; source_url: string; reference_period: string; future_period: string; scenario: string; resolution: string; methodology_version: string; generated_at: string; files: Array<{ model: string; experiment: string; variable: string; year: number; url: string; sha256_subset?: string; retrieved_at?: string; subsets?: Array<{ params: Record<string, string | number>; sha256_subset: string; retrieved_at: string }> }> }
  average: { historical_temperature_c: number; projected_temperature_c: number; temperature_change_c: number; historical_precipitation_mm_year: number; projected_precipitation_mm_year: number; precipitation_change_mm_year: number }
  members: Array<{ model: string; historical_temperature_c: number; projected_temperature_c: number; temperature_change_c: number; historical_precipitation_mm_year: number; projected_precipitation_mm_year: number; precipitation_change_mm_year: number; cell_longitude: number; cell_latitude: number }>
  notice: string
}

const number = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
const difference = (value: number) => `${value > 0 ? '+' : ''}${number(value)}`

export function NasaProjectionPanel({ ibgeId, municipalityName, onUnavailable }: { ibgeId: string; municipalityName: string; onUnavailable: () => void }) {
  const [projection, setProjection] = useState<NasaProjection | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [variable, setVariable] = useState<'temperature' | 'precipitation'>('temperature')

  useEffect(() => {
    const controller = new AbortController()
    setError('')
    api<NasaProjection>(`/climate/municipalities/${ibgeId}/nasa-projection`, { signal: controller.signal })
      .then((result) => { if (!controller.signal.aborted) setProjection(result) })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return
        if (reason instanceof ApiError && (reason.status === 404 || reason.status === 409)) onUnavailable()
        else setError(reason instanceof Error ? reason.message : 'Não foi possível consultar a projeção NASA.')
      })
    return () => controller.abort()
  }, [ibgeId, attempt, onUnavailable])

  const average = projection?.average
  const chart = projection ? [
    { name: 'Histórico', value: variable === 'temperature' ? projection.average.historical_temperature_c : projection.average.historical_precipitation_mm_year },
    ...projection.members.map((member) => ({ name: member.model, value: variable === 'temperature' ? member.projected_temperature_c : member.projected_precipitation_mm_year })),
  ] : []

  return <section aria-label="Situação para os próximos anos" className="overflow-hidden rounded-[24px] border border-[#c5dcd8] bg-surface shadow-[0_8px_28px_rgba(33,81,78,.07)]">
    <div className="bg-[#e7f1e8] p-6 sm:p-8">
      <div className="flex items-center gap-3"><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-white text-forest-800"><CloudSun className="h-6 w-6" /></span><p className="text-xs font-bold tracking-[.12em] text-forest-800 uppercase">Projeção climática · {municipalityName}</p></div>
      <h2 className="mt-5 max-w-2xl font-display text-[34px] leading-[1.1] text-forest-950 sm:text-[42px]">Como o clima pode mudar nesta cidade?</h2>
      <p className="mt-4 max-w-2xl text-base leading-7 text-forest-900">Um primeiro cenário compara as simulações de três modelos para 2041–2060 com o período histórico de 1995–2014.</p>
      <div className="mt-5 flex flex-wrap gap-2"><span className="rounded-full bg-forest-900 px-4 py-2 text-sm font-bold text-white">2041–2060</span><span className="rounded-full border border-[#b7cbbb] bg-white px-4 py-2 text-sm font-bold text-forest-900">SSP2-4.5 · emissões intermediárias</span><span className="rounded-full border border-[#b7cbbb] bg-white px-4 py-2 text-sm font-bold text-forest-900">Exploratória · NASA</span></div>
      <p className="mt-4 rounded-xl bg-white/80 p-4 text-base leading-7 text-forest-900"><strong>Como interpretar:</strong> são projeções exploratórias, não previsão do tempo nem alerta. Ainda não foram validadas com observações locais e especialistas. A faixa entre modelos mostra divergência, não probabilidade.</p>
    </div>
    <div className="p-5 sm:p-8" aria-live="polite">
      {!projection && !error && <p role="status" className="rounded-xl bg-water-soft px-5 py-4 text-base text-water">Consultando projeção climática da NASA…</p>}
      {error && <ErrorBlock message={error} onRetry={() => setAttempt((current) => current + 1)} />}
      {projection && average && <div className="space-y-5">
        <div className="grid gap-4 md:grid-cols-2">
          <article className="rounded-2xl border border-[#c5dedb] bg-[#eff8f7] p-5 sm:p-6"><p className="text-sm font-bold tracking-wide text-[#286a71] uppercase">Referência histórica simulada</p><h3 className="mt-2 font-display text-[29px] leading-tight text-forest-950">1995–2014</h3><p className="mt-2 text-base leading-6 text-[#345b5b]">Média dos três modelos; não são observações de estação.</p><dl className="mt-6 space-y-4 border-t border-[#c5dedb] pt-5"><div><dt className="flex items-center gap-2 text-sm font-semibold text-[#345b5b]"><ThermometerSun className="h-4 w-4" />Temperatura média anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(average.historical_temperature_c)} °C</dd></div><div><dt className="flex items-center gap-2 text-sm font-semibold text-[#345b5b]"><CloudRain className="h-4 w-4" />Precipitação anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(average.historical_precipitation_mm_year)} <span className="text-lg">mm/ano</span></dd></div></dl></article>
          <article className="rounded-2xl border border-[#f0cbb6] bg-[#fff2e9] p-5 sm:p-6"><p className="text-sm font-bold tracking-wide text-[#9a5134] uppercase">Cenário futuro · SSP2-4.5</p><h3 className="mt-2 font-display text-[29px] leading-tight text-forest-950">2041–2060</h3><p className="mt-2 text-base leading-6 text-[#755344]">Média aritmética das projeções dos três modelos.</p><dl className="mt-6 space-y-4 border-t border-[#f0cbb6] pt-5"><div><dt className="flex items-center gap-2 text-sm font-semibold text-[#755344]"><ThermometerSun className="h-4 w-4" />Temperatura média anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(average.projected_temperature_c)} °C <span className="text-base">({difference(average.temperature_change_c)} °C)</span></dd></div><div><dt className="flex items-center gap-2 text-sm font-semibold text-[#755344]"><CloudRain className="h-4 w-4" />Precipitação anual</dt><dd className="mt-1 font-display text-[32px] leading-tight text-forest-950">{number(average.projected_precipitation_mm_year)} <span className="text-lg">mm/ano</span></dd><dd className="text-sm text-[#755344]">Diferença: {difference(average.precipitation_change_mm_year)} mm/ano</dd></div></dl></article>
        </div>
        <section aria-label="Gráfico comparativo dos modelos climáticos" className="min-w-0 rounded-2xl border border-[#c5dcd8] bg-white p-5 sm:p-6"><div className="flex flex-wrap items-end justify-between gap-3"><div><h3 className="text-lg font-bold text-forest-950">Referência simulada e modelos futuros</h3><p className="mt-1 text-sm leading-6 text-muted">Média histórica dos modelos comparada a cada projeção futura.</p></div><label className="text-sm font-bold text-forest-900">Indicador<select value={variable} onChange={(event) => setVariable(event.target.value as 'temperature' | 'precipitation')} className="ml-2 min-h-11 rounded-xl border border-line bg-white px-3"><option value="temperature">Temperatura</option><option value="precipitation">Precipitação</option></select></label></div><div className="mt-5 h-72 w-full" role="img" aria-label={`Referência simulada e modelos futuros: ${variable === 'temperature' ? 'temperatura em graus Celsius' : 'precipitação em milímetros por ano'}. Os valores também estão na tabela.`}><ResponsiveContainer width="100%" height="100%"><BarChart data={chart} margin={{ top: 5, right: 10, left: 5, bottom: 35 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 11 }} angle={-12} textAnchor="end" interval={0} /><YAxis width={55} domain={['auto', 'auto']} tick={{ fontSize: 11 }} /><Tooltip formatter={(value) => typeof value === 'number' ? `${number(value)} ${variable === 'temperature' ? '°C' : 'mm/ano'}` : 'Não disponível'} /><Bar dataKey="value" name={variable === 'temperature' ? 'Temperatura' : 'Precipitação'} fill="#3f806d" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div></section>
        <section className="rounded-2xl border border-[#c5dcd8] bg-[#f6faf6] p-5 sm:p-6"><h3 className="text-lg font-bold text-forest-950">Comparação entre os três modelos</h3><p className="mt-2 text-sm leading-6 text-forest-900">Diferença em relação à simulação histórica do próprio modelo. Valores positivos indicam aumento; negativos, redução.</p><div className="mt-4 overflow-x-auto"><table className="w-full min-w-[500px] text-left text-sm"><caption className="sr-only">Resultados por modelo climático</caption><thead><tr><th className="p-2">Modelo</th><th className="p-2">Temperatura futura</th><th className="p-2">Mudança</th><th className="p-2">Chuva futura</th><th className="p-2">Mudança</th></tr></thead><tbody>{projection.members.map((member) => <tr key={member.model} className="border-t border-line"><th className="p-2">{member.model}</th><td className="p-2">{number(member.projected_temperature_c)} °C</td><td className="p-2">{difference(member.temperature_change_c)} °C</td><td className="p-2">{number(member.projected_precipitation_mm_year)} mm/ano</td><td className="p-2">{difference(member.precipitation_change_mm_year)} mm/ano</td></tr>)}</tbody></table></div><div className="mt-4 rounded-xl bg-white p-4 text-sm leading-6 text-forest-900"><p><strong>Faixa de mudanças entre os modelos:</strong></p><p>Temperatura: {difference(Math.min(...projection.members.map((member) => member.temperature_change_c)))} a {difference(Math.max(...projection.members.map((member) => member.temperature_change_c)))} °C.</p><p>Precipitação: {difference(Math.min(...projection.members.map((member) => member.precipitation_change_mm_year)))} a {difference(Math.max(...projection.members.map((member) => member.precipitation_change_mm_year)))} mm/ano.</p><p className="mt-2">A faixa não é intervalo de confiança nem probabilidade.</p></div></section>
        <DataNotice tone="warning">{projection.notice} Outros cenários e períodos ainda não estão disponíveis nesta fonte.</DataNotice>
        <details className="rounded-xl border border-line bg-[#f7faf5] p-4"><summary className="cursor-pointer text-sm font-bold text-forest-950">Fonte, metodologia e rastreabilidade</summary><div className="mt-3 space-y-3 text-sm leading-6 text-forest-900"><p>NASA NEX-GDDP-CMIP6 v2.0 · {projection.source.resolution} · membro r1i1p1f1 · extração do ponto interior IBGE 2025 na célula mais próxima. Não representa a média espacial do município.</p><p>Temperatura: média diária anual em Kelvin convertida para °C, seguida da média dos 20 anos. Precipitação: soma diária anual, convertida de kg/m²/s para mm/dia, seguida da média dos 20 anos. Cada modelo tem sua própria referência histórica simulada.</p><p>Catálogo gerado em {new Date(projection.source.generated_at).toLocaleDateString('pt-BR')} · método {projection.source.methodology_version} · {projection.source.files.length} conjuntos anuais de origem. Validação independente com estações e especialistas ainda não foi concluída.</p></div></details>
        <a href={projection.source.source_url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-water underline underline-offset-4">Consultar a fonte NASA <ExternalLink className="h-4 w-4" /></a>
      </div>}
    </div>
  </section>
}
