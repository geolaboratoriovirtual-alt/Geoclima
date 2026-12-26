import { AlertTriangle } from 'lucide-react'
import { DataNotice, LoadingBlock } from '@/components/Feedback'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

type RiskData = {
  ibge_id: string
  available: boolean
  source_status: 'unchanged' | 'changed' | 'not_available'
  notice: string
  metadata: { municipality_count: number; source_sector_count: number; unassigned_sector_count: number; processed_at: string; provenance: string }
  record: null | { sector_count: number; hazards: Record<string, number>; risk_grades: Record<string, number>; vulnerability_grades: Record<string, number>; organizations: Record<string, number>; earliest_date: string | null; latest_date: string | null; missing_dates: number }
}

const dateLabel = (value: string | null) => value ? value.split('-').reverse().join('/') : 'não informada'
const entries = (values: Record<string, number>) => Object.entries(values).sort((first, second) => second[1] - first[1] || first[0].localeCompare(second[0], 'pt-BR'))

export function RiskZonesPanel({ ibgeId }: { ibgeId: string }) {
  const risk = useAsync(() => api<RiskData>(`/local-data/municipalities/${ibgeId}/risk`), [ibgeId])
  const data = risk.data?.ibge_id === ibgeId ? risk.data : null
  return <section className="rounded-[22px] border border-[#e7d2b5] bg-surface p-6">
    <div className="flex items-center gap-2"><AlertTriangle className="h-5 w-5 text-[#a85b21]" /><h2 className="font-display text-[26px] text-forest-950">Registros territoriais · setores de risco</h2></div>
    {risk.loading ? <div className="mt-4"><LoadingBlock label="Consultando setores da base local…" /></div> : risk.error ? <div className="mt-4"><DataNotice tone="warning">A base de setores não está disponível neste servidor. Isso não significa ausência de risco.</DataNotice></div> : data && <div className="mt-4 space-y-4">
      {data.record ? <>
        <div className="rounded-xl bg-[#fff1df] p-4"><p className="text-sm font-semibold text-[#81501f]">Registros no arquivo local</p><p className="mt-1 font-display text-3xl text-forest-950">{new Intl.NumberFormat('pt-BR').format(data.record.sector_count)} setores</p><p className="mt-2 text-sm leading-6 text-forest-800">Datas dos setores: {dateLabel(data.record.earliest_date)} a {dateLabel(data.record.latest_date)}{data.record.missing_dates ? ` · ${data.record.missing_dates} sem data válida` : ''}.</p></div>
        <div><h3 className="text-sm font-bold text-forest-950">Tipologias informadas nos setores</h3><div className="mt-2 flex flex-wrap gap-2">{entries(data.record.hazards).map(([name, count]) => <span key={name} className="rounded-full bg-[#edf1e9] px-3 py-2 text-sm text-forest-900">{name}: {count}</span>)}</div><p className="mt-2 text-xs leading-5 text-muted">Um setor pode ter mais de uma tipologia; os números não devem ser somados como setores distintos.</p></div>
        <div><h3 className="text-sm font-bold text-forest-950">Grau de risco atribuído aos setores</h3><p className="mt-2 text-sm leading-6 text-forest-800">{entries(data.record.risk_grades).map(([name, count]) => `${name}: ${count}`).join(' · ')}</p><p className="mt-2 text-xs leading-5 text-muted">Classificações individuais do levantamento original, não uma classificação atual do município.</p></div>
        <p className="text-xs leading-5 text-muted">Órgãos registrados nos atributos: {entries(data.record.organizations).map(([name]) => name).join(', ')}.</p>
      </> : <div className="rounded-xl bg-[#fff1df] p-4"><p className="text-base font-bold text-forest-950">Sem setores cadastrados na fonte consultada</p><p className="mt-2 text-sm leading-6 text-forest-800">Isso não significa que o município não tenha áreas de risco.</p></div>}
      <p className="text-xs leading-5 text-muted">Resumo gerado em {new Date(data.metadata.processed_at).toLocaleString('pt-BR')}. {data.source_status === 'changed' ? 'A base original mudou: é necessário refazer o processamento.' : data.source_status === 'not_available' ? 'A base original não está acessível para verificar alterações.' : 'A cópia original não apresentou alterações de tamanho ou data desde o processamento.'}</p>
      <DataNotice tone="warning">{data.notice} O arquivo contém {new Intl.NumberFormat('pt-BR').format(data.metadata.source_sector_count)} setores em {new Intl.NumberFormat('pt-BR').format(data.metadata.municipality_count)} municípios. {data.metadata.provenance} Confirme os dados e intervenções com a Defesa Civil e a fonte responsável.</DataNotice>
    </div>}
  </section>
}
