import { DataNotice, ErrorBlock } from '@/components/Feedback'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

type Station = { codestacao: string; nome: string | null; tipoestacao_descricao: string | null; dh_ultima_remessa: string | null }
type Metrics = { count: number; mae: number | null; rmse: number | null }
type Quarter = { year: number; season: string; station_mm: number; chirps_mm: number; models_mm: Record<'A' | 'B' | 'C', number> }
type Comparison = { station: Station; period: string; generated_at: string; reviewed_months: number; reviewer: string; review_method: string; reviewed_csv_sha256: string; metrics: Record<'chirps' | 'A' | 'B' | 'C', Metrics>; quarters: Quarter[] }
type CemadenResult = { status: 'pending' | 'outside_pilot' | 'stations_available' | 'comparison_available'; message?: string; stations?: Station[]; catalog_retrieved_at?: string; source?: string; comparison?: Comparison }

const number = (value: number | null) => value == null ? 'Não disponível' : new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)

export function CemadenPilotPanel({ ibgeId }: { ibgeId: string }) {
  const result = useAsync(() => api<CemadenResult>(`/climate/municipalities/${ibgeId}/cemaden-pilot`), [ibgeId])
  const data = result.data
  const comparison = data?.comparison
  return <section aria-label="Observações do Cemaden no piloto" className="mt-6 rounded-2xl border border-[#c5dcd8] bg-[#f6faf8] p-5 sm:p-6">
    <p className="text-xs font-bold tracking-wide text-forest-700 uppercase">Observações · Cemaden</p>
    <h3 className="mt-2 text-lg font-bold text-forest-950">Comparação com estações de chuva</h3>
    <p className="mt-2 text-sm leading-6 text-muted">Medições em uma estação e médias do município representam escalas diferentes. Esta análise não é alerta oficial nem validação científica concluída.</p>
    {result.loading && <p role="status" className="mt-4 text-sm text-muted">Consultando o cadastro processado…</p>}
    {result.error && <div className="mt-4"><ErrorBlock message={result.error.message} onRetry={result.refresh} /></div>}
    {data && (data.status === 'pending' || data.status === 'outside_pilot') && <p className="mt-4 rounded-xl bg-white p-4 text-sm leading-6 text-forest-900"><strong>Não disponível.</strong> {data.message}</p>}
    {data?.stations && <div className="mt-4 space-y-4"><p className="text-sm leading-6 text-forest-900"><strong>{data.stations.length}</strong> estações no cadastro recebido para este município, em {data.catalog_retrieved_at ? new Date(data.catalog_retrieved_at).toLocaleDateString('pt-BR') : 'data não disponível'}. A presença no cadastro não comprova funcionamento, cobertura histórica ou qualidade das medições.</p>
      {data.stations.length > 0 && <details className="rounded-xl border border-line bg-white p-4"><summary className="cursor-pointer text-sm font-bold text-forest-900">Ver estações cadastradas</summary><ul className="mt-3 space-y-2 text-sm text-muted">{data.stations.map((station) => <li key={station.codestacao}>{station.nome || 'Nome não informado'} · {station.codestacao} · {station.tipoestacao_descricao || 'Tipo não informado'} · última remessa: {station.dh_ultima_remessa || 'Não disponível'}</li>)}</ul></details>}
      {!comparison && <DataNotice>A comparação de chuva ainda não está disponível. São necessárias séries de uma estação com períodos completos e revisão documentada.</DataNotice>}
    </div>}
    {comparison && <div className="mt-5 space-y-4"><div className="rounded-xl bg-white p-4"><p className="text-sm leading-6 text-forest-900"><strong>Estação:</strong> {comparison.station.nome || 'Nome não informado'} ({comparison.station.codestacao}) · <strong>Período reservado:</strong> {comparison.period} · <strong>Meses revisados:</strong> {comparison.reviewed_months}</p><p className="mt-2 text-sm leading-6 text-muted">Mesmos trimestres com chuva observada completa, CHIRPS e previsões retrospectivas dos três modelos. Erros em mm/trimestre; menor não demonstra, sozinho, superioridade futura.</p></div>
      <div className="overflow-x-auto rounded-xl border border-line bg-white"><table className="w-full min-w-[440px] text-left text-sm"><caption className="sr-only">Erros comparados à estação Cemaden no período reservado</caption><thead className="bg-[#edf1e9]"><tr><th className="p-3">Referência ou modelo</th><th className="p-3">Trimestres</th><th className="p-3">MAE</th><th className="p-3">RMSE</th></tr></thead><tbody>{([['chirps', 'CHIRPS municipal'], ['A', 'Modelo A · sem ENSO'], ['B', 'Modelo B · com ENSO'], ['C', 'Modelo C · ENSO + tendência']] as const).map(([key, label]) => <tr key={key} className="border-t border-line"><th className="p-3">{label}</th><td className="p-3">{comparison.metrics[key].count}</td><td className="p-3">{number(comparison.metrics[key].mae)}</td><td className="p-3">{number(comparison.metrics[key].rmse)}</td></tr>)}</tbody></table></div>
      {comparison.quarters.length === 0 && <DataNotice>Nenhum trimestre completo em comum. Não há métricas comparáveis.</DataNotice>}
      <details className="rounded-xl border border-line bg-white p-4"><summary className="cursor-pointer text-sm font-bold text-forest-900">Revisão, fontes e limitações</summary><div className="mt-3 space-y-2 text-sm leading-6 text-muted"><p>Revisão declarada: {comparison.reviewer}. Método: {comparison.review_method}</p><p>Dados mensais revisados em {comparison.reviewed_months} meses; comparação gerada em {new Date(comparison.generated_at).toLocaleDateString('pt-BR')}. A revisão é declarada pelo responsável e não foi auditada automaticamente.</p><p className="break-all">SHA-256 do CSV revisado: {comparison.reviewed_csv_sha256}</p><p>O CHIRPS pode incorporar medições de estações. A independência entre fontes não foi verificada. Observações revisadas, diferenças de período e de escala e amostras pequenas limitam a interpretação.</p></div></details>
    </div>}
    <p className="mt-4 text-sm"><a href="https://sws.cemaden.gov.br/PED/api/ui/" target="_blank" rel="noreferrer" className="font-semibold text-water underline">Consultar documentação oficial do Cemaden</a></p>
  </section>
}
