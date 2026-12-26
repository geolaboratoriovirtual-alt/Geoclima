import { useState } from 'react'
import { GitCompareArrows } from 'lucide-react'
import { Link } from 'react-router-dom'
import { DataNotice } from '@/components/Feedback'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

type Analog = {
  ibge_id: string
  period: string
  baseline_period: string
  model: string
  scenario: string
  resolution: string
  catalog_municipalities: number
  skipped_municipalities: number
  notice: string
  variables: Array<{ band: number; name: string; future: number; national_standard_deviation: number }>
  candidates: Array<{ ibge_id: string; name: string; state: string; values: number[]; distance: number }>
}

const number = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)

export function ClimateAnalogPanel({ ibgeId }: { ibgeId: string }) {
  const [enabled, setEnabled] = useState(false)
  const [period, setPeriod] = useState<'2041-2060' | '2061-2080'>('2061-2080')
  const result = useAsync(() => enabled ? api<Analog>(`/climate/municipalities/${ibgeId}/analogs?period=${period}`) : Promise.resolve(null), [enabled, ibgeId, period])
  const data = result.data?.ibge_id === ibgeId && result.data.period === period ? result.data : null
  return <section className="rounded-[22px] border border-[#eac8a9] bg-[#fff8f0] p-6">
    <div className="flex items-center gap-2"><GitCompareArrows className="h-5 w-5 text-[#9a5134]" /><h2 className="font-display text-[26px] text-forest-950">Onde encontrar um clima parecido?</h2></div>
    <p className="mt-3 text-sm leading-6 text-forest-900">Compare uma projeção para este município com a referência histórica de outras cidades brasileiras. A busca é experimental e não descreve o clima atual dessas cidades. Escolha o período desta comparação separadamente da projeção acima.</p>
    <button type="button" onClick={() => setEnabled(!enabled)} aria-expanded={enabled} className="mt-4 min-h-11 rounded-full bg-forest-900 px-5 text-sm font-semibold text-white hover:bg-forest-800">{enabled ? 'Ocultar comparação' : 'Explorar cidades candidatas'}</button>
    {enabled && <div className="mt-5 space-y-4">
      <label className="block text-sm font-bold text-forest-900">Período futuro deste município <select value={period} onChange={(event) => setPeriod(event.target.value as typeof period)} className="mt-2 block min-h-11 rounded-lg border border-line bg-white px-3 text-sm"><option value="2041-2060">Médio prazo · 2041–2060</option><option value="2061-2080">Longo prazo · 2061–2080</option></select></label>
      {result.loading ? <p role="status" className="text-sm text-muted">Comparando os dados climáticos…</p> : result.error ? <DataNotice tone="warning">Comparação indisponível: {result.error.message}</DataNotice> : data && <>
        <p className="text-sm leading-6 text-forest-900">As três menores distâncias entre {new Intl.NumberFormat('pt-BR').format(data.catalog_municipalities)} territórios de nível municipal com dados válidos, incluindo o Distrito Federal e Fernando de Noronha. A posição na lista não comprova que exista um bom análogo.</p>
        <div className="grid gap-3 md:grid-cols-3">{data.candidates.map((candidate, index) => <article key={candidate.ibge_id} className="rounded-xl border border-[#e9d5bf] bg-white p-4"><p className="text-xs font-bold text-[#9a5134]">CANDIDATA {index + 1}</p><h3 className="mt-2 font-display text-xl text-forest-950">{candidate.name} · {candidate.state}</h3><p className="mt-1 text-xs text-muted">Distância padronizada: {new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(candidate.distance)} · menor é mais próximo</p><Link to={`/municipio/${candidate.ibge_id}`} className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-water underline underline-offset-4">Ver ficha municipal</Link></article>)}</div>
        <details className="rounded-xl bg-white p-4"><summary className="cursor-pointer text-sm font-bold text-forest-900">Ver variáveis e método</summary><div className="mt-3 space-y-2 text-sm leading-6 text-forest-900">{data.variables.map((variable) => <p key={variable.band}>{variable.name}: <strong>{number(variable.future)}</strong> na projeção; desvio-padrão das referências municipais: {number(variable.national_standard_deviation)}.</p>)}<p>Distância = raiz da média dos quadrados das diferenças de cada variável, divididas pelo desvio-padrão dessas referências. Cada variável tem o mesmo peso; não há correção por correlação entre variáveis. Municípios sem amostra válida: {data.skipped_municipalities}.</p></div></details>
        <DataNotice tone="warning">{data.notice} Cenário {data.model}, {data.scenario}, grade de {data.resolution}. Não substitui análise climatológica independente.</DataNotice>
      </>}
    </div>}
  </section>
}
