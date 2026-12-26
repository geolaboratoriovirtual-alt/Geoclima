import { api, formatDate } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

interface WeatherRecord {
  source: string
  source_name: string
  product: string
  data_kind: string
  valid_at: string
  variable: string
  value: number | null
  unit: string | null
  model: string
  spatial_support: string
  time_basis: string
  collected_at: string
}

const variables: Record<string, string> = {
  temperature_2m_max: 'Temperatura máxima', temperature_2m_min: 'Temperatura mínima',
  temperature_2m_mean: 'Temperatura média', precipitation_sum: 'Precipitação',
  relative_humidity_2m_mean: 'Umidade média', relative_humidity_2m_max: 'Umidade máxima',
  relative_humidity_2m_min: 'Umidade mínima', wind_speed_10m_max: 'Vento máximo',
  wind_speed_10m_mean: 'Vento médio', surface_pressure_mean: 'Pressão média',
  shortwave_radiation_sum: 'Radiação',
}

export function WeatherRecordsPanel({ ibgeId }: { ibgeId: string }) {
  const response = useAsync(() => api<{ ibge_id: string; records: WeatherRecord[] }>(`/climate/municipalities/${ibgeId}/weather-records`), [ibgeId])
  const records = response.data?.ibge_id === ibgeId ? response.data.records : []
  const groups = Array.from(new Set(records.map((record) => `${record.source}|${record.product}`)))
  return <section className="rounded-[22px] border border-line bg-surface p-6">
    <h2 className="font-display text-[27px] text-forest-950">Dados meteorológicos coletados</h2>
    <p className="mt-2 text-xs leading-5 text-muted">Última coleta armazenada para cada fonte e produto; previsões e históricos em grade não são observações de estações nem avisos de risco.</p>
    {response.loading ? <p className="mt-4 text-xs text-muted">Consultando registros…</p> : response.error ? <p className="mt-4 text-xs text-muted">Registros persistidos indisponíveis: {response.error.message}</p> : groups.length === 0 ? <p className="mt-4 text-xs text-muted">Nenhuma coleta persistida para este município.</p> : <div className="mt-4 space-y-4">{groups.map((group) => {
      const items = records.filter((record) => `${record.source}|${record.product}` === group)
      const first = items[0]
      return <details key={group} className="rounded-xl border border-line p-4"><summary className="cursor-pointer text-sm font-semibold text-forest-900">{first.source_name} · {first.product} · {items.length} valores</summary><p className="mt-2 text-xs leading-5 text-muted">{first.spatial_support} {first.model} Coletado em {formatDate(first.collected_at)}. {first.time_basis}.</p><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[420px] text-left text-xs"><thead><tr className="bg-[#edf1e9]"><th className="p-2">Data</th><th className="p-2">Variável</th><th className="p-2">Valor</th></tr></thead><tbody>{items.slice(0, 40).map((item, index) => <tr key={`${item.valid_at}-${item.variable}-${index}`} className="border-b border-line"><td className="p-2">{item.valid_at}</td><td className="p-2">{variables[item.variable] ?? item.variable}</td><td className="p-2">{item.value == null ? 'Não disponível' : `${item.value} ${item.unit ?? ''}`}</td></tr>)}</tbody></table></div>{items.length > 40 && <p className="mt-2 text-xs text-muted">Exibidos 40 de {items.length} valores da última coleta.</p>}</details>
    })}</div>}
  </section>
}
