import { useState } from 'react'
import { Grid3X3, Play } from 'lucide-react'
import { DataNotice, ErrorBlock } from '@/components/Feedback'
import { api } from '@/lib/api'

interface SpatialResult {
  analysis_id: number
  input: { municipalities: number; observations: number; missing_values: number }
  weights: { type: string; islands: string[] }
  permutations: number
  seed: number
  alpha: number
  moran_global: { I: number; p_sim: number; expected_I: number; interpretation: string }
  multiple_testing: { method: string }
  lisa: Array<{ ibge_id: string; cluster: string; significant: boolean; p_value: number | null; q_value: number | null }>
}

export function SpatialAnalysisPanel({ stateUf }: { stateUf: string }) {
  const [indicator, setIndicator] = useState('')
  const [version, setVersion] = useState('')
  const [year, setYear] = useState('2022')
  const [contiguity, setContiguity] = useState('queen')
  const [permutations, setPermutations] = useState('999')
  const [seed, setSeed] = useState('42')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<SpatialResult | null>(null)

  const execute = async () => {
    setLoading(true); setError(''); setResult(null)
    try {
      setResult(await api<SpatialResult>('/spatial-analysis/moran', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ state: stateUf, indicator_code: indicator, methodology_version: version, reference_year: Number(year), contiguity, permutations: Number(permutations), seed: Number(seed), alpha: 0.05 }),
      }))
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Não foi possível executar a análise.') }
    finally { setLoading(false) }
  }

  const clusterCount = (cluster: string) => result?.lisa.filter((item) => item.cluster === cluster && item.significant).length ?? 0

  return (
    <div className="mt-4 rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <h3 className="flex items-center gap-2 text-sm font-semibold text-forest-950"><Grid3X3 className="h-4 w-4 text-forest-700" />Executar Moran Global e LISA · {stateUf}</h3>
      <p className="mt-2 text-xs leading-5 text-muted">Informe exatamente o código, o ano e a versão de um indicador persistido no PostGIS. O resultado é gravado com seus parâmetros para reprodução.</p>
      <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label className="text-[10px] font-semibold text-muted uppercase">Código do indicador<input required value={indicator} onChange={(event) => setIndicator(event.target.value)} placeholder="ex.: temperatura_media" className="mt-2 h-11 w-full rounded-xl border border-line bg-white px-3 text-xs font-normal text-ink normal-case" /></label>
        <label className="text-[10px] font-semibold text-muted uppercase">Versão metodológica<input required value={version} onChange={(event) => setVersion(event.target.value)} placeholder="ex.: 0.1.0" className="mt-2 h-11 w-full rounded-xl border border-line bg-white px-3 text-xs font-normal text-ink normal-case" /></label>
        <label className="text-[10px] font-semibold text-muted uppercase">Ano de referência<input type="number" min="1900" max="2200" value={year} onChange={(event) => setYear(event.target.value)} className="mt-2 h-11 w-full rounded-xl border border-line bg-white px-3 text-xs font-normal text-ink normal-case" /></label>
        <label className="text-[10px] font-semibold text-muted uppercase">Matriz de vizinhança<select value={contiguity} onChange={(event) => setContiguity(event.target.value)} className="mt-2 h-11 w-full rounded-xl border border-line bg-white px-3 text-xs font-normal text-ink normal-case"><option value="queen">Queen · linha padronizada</option><option value="rook">Rook · linha padronizada</option></select></label>
        <label className="text-[10px] font-semibold text-muted uppercase">Permutações<input type="number" min="1" max="9999" value={permutations} onChange={(event) => setPermutations(event.target.value)} className="mt-2 h-11 w-full rounded-xl border border-line bg-white px-3 text-xs font-normal text-ink normal-case" /></label>
        <label className="text-[10px] font-semibold text-muted uppercase">Semente aleatória<input type="number" min="0" value={seed} onChange={(event) => setSeed(event.target.value)} className="mt-2 h-11 w-full rounded-xl border border-line bg-white px-3 text-xs font-normal text-ink normal-case" /></label>
      </div>
      <button onClick={execute} disabled={loading || !indicator || !version} className="mt-5 inline-flex min-h-11 items-center gap-2 rounded-full bg-forest-900 px-5 text-xs font-semibold text-white hover:bg-forest-800 disabled:opacity-50"><Play className="h-4 w-4" />{loading ? 'Calculando…' : 'Executar análise espacial'}</button>
      {error && <div className="mt-4"><ErrorBlock message={error} /></div>}
      {result && <div className="mt-5"><div className="grid gap-3 sm:grid-cols-4">{[['I de Moran', result.moran_global.I.toFixed(4)], ['p permutacional', result.moran_global.p_sim.toFixed(4)], ['Observações', String(result.input.observations)], ['Registro', `#${result.analysis_id}`]].map(([label, value]) => <div key={label} className="rounded-xl bg-[#edf1e9] p-4"><p className="text-[9px] font-semibold tracking-wide text-muted uppercase">{label}</p><p className="mt-2 font-display text-2xl text-forest-950">{value}</p></div>)}</div><p className="mt-4 text-xs leading-5 text-muted">{result.moran_global.interpretation} Significância de 5% e correção {result.multiple_testing.method}. {result.input.missing_values} valores ausentes foram preservados.</p><div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">{[['high_high', 'Alta–alta'], ['low_low', 'Baixa–baixa'], ['high_low', 'Outlier alto–baixo'], ['low_high', 'Outlier baixo–alto']].map(([key, label]) => <div key={key} className="rounded-xl border border-line p-3 text-center"><p className="font-display text-2xl text-forest-900">{clusterCount(key)}</p><p className="mt-1 text-[10px] text-muted">{label}</p></div>)}</div><div className="mt-4"><DataNotice>Ilhas: {result.weights.islands.length}. Permutações: {result.permutations}. Semente: {result.seed}. A interpretação deve considerar escala, MAUP e estrutura de vizinhança.</DataNotice></div></div>}
    </div>
  )
}
