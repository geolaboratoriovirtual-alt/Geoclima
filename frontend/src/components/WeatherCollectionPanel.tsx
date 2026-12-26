import { useState } from 'react'
import { api } from '@/lib/api'

interface WeatherResult {
  status: 'success' | 'partial'
  records_received: number
  records_persisted: number
  message: string
  data: {
    ibge_id: string
    data_kind: string
    timezone: string | null
    spatial_support: string
    model: string
    collected_at: string
    units: Record<string, string | null>
    series: Array<Record<string, string | number | null>>
  }
}

const products = {
  'inmet:forecast': 'INMET · previsão municipal',
  'open_meteo:forecast': 'Open-Meteo · previsão de 7 dias',
  'open_meteo:archive': 'Open-Meteo · histórico em grade',
  'nasa_power:daily_point': 'NASA POWER · histórico em grade',
} as const

export function WeatherCollectionPanel({ token, onComplete }: { token: string; onComplete: () => void }) {
  const [selection, setSelection] = useState<keyof typeof products>('inmet:forecast')
  const [municipality, setMunicipality] = useState('3136207')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<WeatherResult | null>(null)
  const isArchive = selection.endsWith(':archive') || selection.endsWith(':daily_point')

  async function collect() {
    if (!token) { setError('Informe o token administrativo acima.'); return }
    if (!/^\d{7}$/.test(municipality)) { setError('Informe um código municipal IBGE com sete dígitos.'); return }
    const [source, product] = selection.split(':')
    const query = new URLSearchParams({ product })
    if (isArchive && start) query.set('start', start)
    if (isArchive && end) query.set('end', end)
    setPending(true); setError(''); setResult(null)
    try {
      const data = await api<WeatherResult>(`/admin/collections/${source}/municipalities/${municipality}?${query}`, {
        method: 'POST', headers: { Authorization: `Bearer ${token}` },
      })
      setResult(data); onComplete()
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Não foi possível consultar a fonte.') }
    finally { setPending(false) }
  }

  const value = (item: Record<string, string | number | null>, field: string) => {
    const entry = item[field]
    if (entry == null) return 'Não disponível'
    const unit = result?.data.units[field]
    return `${entry}${unit ? ` ${unit}` : ''}`
  }

  return <section className="mb-6 rounded-[22px] border border-line bg-surface p-5 sm:p-6">
    <h2 className="font-display text-[26px] text-forest-950">Coleta meteorológica por município</h2>
    <p className="mt-2 text-xs leading-5 text-muted">Previsões, reanálises e estimativas de satélite são produtos distintos. Fontes em grade usam um ponto interior da malha IBGE, não uma média municipal. A consulta exige acesso administrativo.</p>
    <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <label className="text-xs font-semibold text-forest-900">Fonte e produto<select value={selection} onChange={(event) => { setSelection(event.target.value as keyof typeof products); setResult(null) }} className="mt-1 min-h-11 w-full rounded-xl border border-line bg-white px-3 text-xs">{Object.entries(products).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label className="text-xs font-semibold text-forest-900">Código IBGE<input value={municipality} onChange={(event) => setMunicipality(event.target.value)} inputMode="numeric" maxLength={7} className="mt-1 min-h-11 w-full rounded-xl border border-line bg-white px-3 text-xs" /></label>
      {isArchive && <><label className="text-xs font-semibold text-forest-900">Início opcional<input type="date" value={start} onChange={(event) => setStart(event.target.value)} className="mt-1 min-h-11 w-full rounded-xl border border-line bg-white px-3 text-xs" /></label><label className="text-xs font-semibold text-forest-900">Fim opcional<input type="date" value={end} onChange={(event) => setEnd(event.target.value)} className="mt-1 min-h-11 w-full rounded-xl border border-line bg-white px-3 text-xs" /></label></>}
    </div>
    <button type="button" onClick={collect} disabled={pending} className="mt-4 min-h-11 rounded-full bg-forest-900 px-5 text-xs font-semibold text-white disabled:opacity-50">{pending ? 'Consultando…' : 'Consultar e coletar'}</button>
    {error && <p role="alert" className="mt-3 text-xs text-alert">{error}</p>}
    {result && <div className="mt-5"><p className="text-xs font-semibold text-forest-900">{result.status === 'partial' ? 'Resposta parcial' : 'Resposta recebida'} · {result.records_received} dias · {result.records_persisted} registros persistidos</p><p className="mt-2 text-xs leading-5 text-muted">{result.message} {result.data.spatial_support} Fuso: {result.data.timezone ?? 'Não informado'}. Modelo: {result.data.model}</p><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[520px] text-left text-xs"><thead><tr className="bg-[#edf1e9]"><th className="p-2">Data</th><th className="p-2">Máxima</th><th className="p-2">Mínima</th><th className="p-2">Chuva</th></tr></thead><tbody>{result.data.series.slice(0, 31).map((row, index) => <tr key={`${row.date}-${index}`} className="border-b border-line"><td className="p-2">{row.date}{row.period && row.period !== 'dia' ? ` · ${row.period}` : ''}</td><td className="p-2">{value(row, 'temperature_2m_max')}</td><td className="p-2">{value(row, 'temperature_2m_min')}</td><td className="p-2">{value(row, 'precipitation_sum')}</td></tr>)}</tbody></table></div>{result.data.series.length > 31 && <p className="mt-2 text-xs text-muted">Exibidos os primeiros 31 dias; a coleta incluiu {result.data.series.length} dias.</p>}</div>}
  </section>
}
