import { useState } from 'react'
import { FlaskConical } from 'lucide-react'
import { CemadenPilotPanel } from '@/components/CemadenPilotPanel'
import { DataNotice, ErrorBlock } from '@/components/Feedback'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

type Metrics = { count: number; mae: number | null; rmse: number | null; correlation: number | null; wape_percent: number | null }
type Model = 'A' | 'B' | 'C'
type Report = { period: string; models: Record<Model, Metrics>; seasons: Record<string, Record<Model, Metrics>> }
type Variable = { label: string; unit: string; reports: { development: Report; holdout: Report } }
type PilotResult = {
  status: 'pending' | 'available'
  message?: string
  municipality?: string
  generated_at?: string
  models?: Record<Model, string>
  variables?: Record<'temperature' | 'rainfall', Variable>
  method?: { version: string; training: string; oni_cutoff: string; holdout: string; fit: string; horizon: string; manifest_sha256?: string; geometry_sha256?: string }
  sources?: { rainfall: { name: string; method: string; url: string; retrieved_at: string[] }; temperature: { name: string; method: string; url: string; retrieved_at: string | null } }
  oni?: { url: string; retrieved_at: string; revision_notice: string }
  local_oni_comparison?: { common_records: number; different_records: number; tolerance_celsius: number; maximum_absolute_difference_celsius: number }
  limitations?: string[]
}

const modelNames: Record<Model, string> = { A: 'Sem ENSO', B: 'Com ENSO', C: 'ENSO + tendência' }
const seasons = [{ value: 'all', label: 'Todas as estações' }, { value: 'JFM', label: 'Jan–mar' }, { value: 'AMJ', label: 'Abr–jun' }, { value: 'JAS', label: 'Jul–set' }, { value: 'OND', label: 'Out–dez' }]
const number = (value: number | null) => value == null ? 'Não disponível' : new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(value)

export function EnsoPilotPanel({ ibgeId }: { ibgeId: string }) {
  const result = useAsync(() => api<PilotResult>(`/climate/municipalities/${ibgeId}/enso`), [ibgeId])
  const [period, setPeriod] = useState<'development' | 'holdout'>('holdout')
  const [season, setSeason] = useState('all')
  const data = result.data

  return <section aria-label="Piloto de previsão climática integrada ao ENSO" className="rounded-[24px] border border-[#c5dcd8] bg-surface p-6 sm:p-8">
    <div className="flex items-start gap-3"><span className="rounded-xl bg-moss-100 p-3 text-forest-800"><FlaskConical className="h-5 w-5" /></span><div><p className="text-xs font-bold tracking-wide text-forest-700 uppercase">Pesquisa em validação · expansão municipal gradual</p><h2 className="mt-2 font-display text-[30px] leading-tight text-forest-950">Previsão climática integrada ao ENSO</h2></div></div>
    <p className="mt-4 text-sm leading-6 text-muted">Comparação retrospectiva dos modelos A, B e C para trimestres históricos. Esta pesquisa é separada das projeções CMIP6 de longo prazo.</p>
    <div className="mt-4"><DataNotice tone="warning">Ainda não há previsão anual ou para cinco anos, probabilidades calibradas ou validação independente com estações. O ENSO só será considerado uma melhoria após avaliação científica.</DataNotice></div>
    {result.loading && <p role="status" className="mt-5 text-sm text-muted">Consultando o piloto…</p>}
    {result.error && <div className="mt-5"><ErrorBlock message={result.error.message} onRetry={result.refresh} /></div>}
    {data && data.status !== 'available' && <div className="mt-5 rounded-xl bg-[#f5f8f3] p-4 text-sm leading-6 text-forest-900"><strong>Não disponível.</strong> {data.message} Os primeiros testes incluíram Belém, Recife, Belo Horizonte, Porto Alegre e Goiânia; a cobertura dos demais municípios depende de séries processadas e verificadas.</div>}
    {data?.status === 'available' && data.variables && data.models && <div className="mt-6 space-y-5">
      <div className="grid gap-3 sm:grid-cols-3">{(['A', 'B', 'C'] as Model[]).map((model) => <article key={model} className="rounded-xl border border-line p-4"><h3 className="font-bold text-forest-950">Modelo {model}: {modelNames[model]}</h3><p className="mt-2 text-xs leading-5 text-muted">{data.models?.[model]}</p></article>)}</div>
      <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm font-semibold text-forest-900">Período de avaliação<select value={period} onChange={(event) => setPeriod(event.target.value as 'development' | 'holdout')} className="mt-2 block min-h-11 w-full rounded-xl border border-line bg-white px-3 text-sm"><option value="holdout">Teste reservado · 2021–2024</option><option value="development">Desenvolvimento · 2001–2020</option></select></label><label className="text-sm font-semibold text-forest-900">Estação<select value={season} onChange={(event) => setSeason(event.target.value)} className="mt-2 block min-h-11 w-full rounded-xl border border-line bg-white px-3 text-sm">{seasons.map((item) => <option value={item.value} key={item.value}>{item.label}</option>)}</select></label></div>
      {(['temperature', 'rainfall'] as const).map((variable) => {
        const item = data.variables![variable]
        const report = item.reports[period]
        const metrics = season === 'all' ? report.models : report.seasons[season]
        return <section key={variable} aria-label={item.label} className="min-w-0 rounded-xl border border-line p-4"><h3 className="text-base font-bold text-forest-950">{item.label}</h3><p className="mt-1 text-xs text-muted">{report.period} · erros em {item.unit}; quanto menores MAE e RMSE, melhor.</p><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[520px] text-left text-sm"><thead className="bg-[#edf1e9] text-xs text-forest-800"><tr><th className="p-2">Modelo</th><th className="p-2">Amostras</th><th className="p-2">MAE</th><th className="p-2">RMSE</th><th className="p-2">Correlação</th>{variable === 'rainfall' && <th className="p-2">Erro agregado %</th>}</tr></thead><tbody>{(['A', 'B', 'C'] as Model[]).map((model) => <tr key={model} className="border-b border-line"><th className="p-2">{model}</th><td className="p-2">{metrics[model].count}</td><td className="p-2">{number(metrics[model].mae)}</td><td className="p-2">{number(metrics[model].rmse)}</td><td className="p-2">{number(metrics[model].correlation)}</td>{variable === 'rainfall' && <td className="p-2">{number(metrics[model].wape_percent)}</td>}</tr>)}</tbody></table></div></section>
      })}
      <p className="text-sm leading-6 text-muted">Resultados retrospectivos não comprovam ganho futuro. A amostra por estação pode ser pequena; dados revisados podem diferir dos disponíveis à época. O erro agregado percentual divide o erro absoluto pela precipitação observada total, quando maior que zero.</p>
      <details className="rounded-xl border border-line p-4"><summary className="cursor-pointer text-sm font-bold text-forest-900">Método, fontes e limitações</summary><div className="mt-3 space-y-3 text-sm leading-6 text-muted"><p>{data.method?.training} {data.method?.holdout} {data.method?.oni_cutoff}</p><p>{data.method?.fit} Método {data.method?.version}.</p>{data.method?.manifest_sha256 && <p className="break-all">SHA-256 do manifesto de entrada: {data.method.manifest_sha256}<br />SHA-256 da geometria utilizada: {data.method.geometry_sha256}</p>}<p><a className="text-water underline" href={data.sources?.rainfall.url} target="_blank" rel="noreferrer">{data.sources?.rainfall.name}</a>: {data.sources?.rainfall.method} Coleta: {data.sources?.rainfall.retrieved_at.map((date) => new Date(date).toLocaleDateString('pt-BR')).join(', ') ?? 'Não disponível'}.</p><p><a className="text-water underline" href={data.sources?.temperature.url} target="_blank" rel="noreferrer">{data.sources?.temperature.name}</a>: {data.sources?.temperature.method} Coleta: {data.sources?.temperature.retrieved_at ? new Date(data.sources.temperature.retrieved_at).toLocaleDateString('pt-BR') : 'Não disponível'}.</p><p><a className="text-water underline" href={data.oni?.url} target="_blank" rel="noreferrer">NOAA ONI e temperatura Niño 3.4</a>. {data.oni?.revision_notice} Coleta: {data.oni?.retrieved_at ? new Date(data.oni.retrieved_at).toLocaleDateString('pt-BR') : 'Não disponível'}.</p>{data.local_oni_comparison && <p>Arquivo local ONI: {data.local_oni_comparison.common_records} períodos comuns; {data.local_oni_comparison.different_records} divergências acima de {number(data.local_oni_comparison.tolerance_celsius)} °C, com diferença máxima de {number(data.local_oni_comparison.maximum_absolute_difference_celsius)} °C. Ele não foi usado para substituir a série NOAA.</p>}<ul className="list-disc space-y-1 pl-5">{data.limitations?.map((item) => <li key={item}>{item}</li>)}</ul></div></details>
    </div>}
    <CemadenPilotPanel ibgeId={ibgeId} />
  </section>
}
