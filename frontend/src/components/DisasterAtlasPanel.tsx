import { useState } from 'react'
import { CloudRain } from 'lucide-react'
import { DataNotice, ErrorBlock } from '@/components/Feedback'
import { api, formatNumber } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

type DisasterRecord = { event_date: string; registration_date: string; cobrade: string; type: string; group: string; status: string; protocol: string }
type DisasterResult = { ibge_id: string; items: DisasterRecord[]; total: number; excluded_for_ibge_code: number; page: number; page_size: number; types: string[]; source: { source: string; source_url: string; period: string; version: string; source_last_modified: string | null; excluded_rows: number; notice: string } }

const years = Array.from({ length: 35 }, (_, index) => 1991 + index)
const formatDay = (value: string) => value.split('-').reverse().join('/')
const selectStyle = 'mt-1 min-h-11 w-full rounded-xl border border-line bg-white px-3 text-sm text-forest-950'

export function DisasterAtlasPanel({ ibgeId, municipalityName }: { ibgeId: string; municipalityName: string }) {
  const [startYear, setStartYear] = useState(1991)
  const [endYear, setEndYear] = useState(2025)
  const [disasterType, setDisasterType] = useState('')
  const [page, setPage] = useState(1)
  const invalidPeriod = startYear > endYear
  const result = useAsync(() => {
    if (invalidPeriod) return Promise.resolve(null)
    const params = new URLSearchParams({ start_year: String(startYear), end_year: String(endYear), page: String(page), page_size: '20' })
    if (disasterType) params.set('disaster_type', disasterType)
    return api<DisasterResult>(`/climate/municipalities/${ibgeId}/disasters?${params}`)
  }, [ibgeId, startYear, endYear, disasterType, page])
  const data = !result.loading && !result.error && !invalidPeriod && result.data?.ibge_id === ibgeId ? result.data : null
  const totalPages = data ? Math.ceil(data.total / data.page_size) : 0

  return <section className="rounded-[22px] border border-line bg-surface p-5 sm:p-6" aria-label="Desastres registrados no Atlas">
    <div className="flex items-start gap-3"><CloudRain className="mt-1 h-5 w-5 shrink-0 text-water" /><div><p className="text-xs font-bold tracking-wide text-forest-700 uppercase">Histórico · Atlas Digital de Desastres</p><h2 className="mt-2 font-display text-[27px] leading-tight text-forest-950">Desastres registrados entre 1991 e 2025</h2><p className="mt-2 text-sm leading-6 text-muted">Município: <strong>{municipalityName}</strong> · código IBGE {ibgeId}</p></div></div>
    <div className="mt-5 grid gap-3 sm:grid-cols-3">
      <label className="text-sm font-semibold text-forest-900">Ano inicial<select className={selectStyle} value={startYear} onChange={(event) => { setStartYear(Number(event.target.value)); setPage(1) }}>{years.map((year) => <option key={year} value={year}>{year}</option>)}</select></label>
      <label className="text-sm font-semibold text-forest-900">Ano final<select className={selectStyle} value={endYear} onChange={(event) => { setEndYear(Number(event.target.value)); setPage(1) }}>{years.map((year) => <option key={year} value={year}>{year}</option>)}</select></label>
      <label className="text-sm font-semibold text-forest-900">Tipo de desastre<select className={selectStyle} value={disasterType} onChange={(event) => { setDisasterType(event.target.value); setPage(1) }}><option value="">Todos os tipos</option>{(result.data?.types ?? []).map((type) => <option key={type} value={type}>{type}</option>)}</select></label>
    </div>
    {invalidPeriod && <p role="alert" className="mt-4 text-sm text-alert">O ano inicial deve ser anterior ou igual ao ano final.</p>}
    {result.loading && !invalidPeriod && <p role="status" className="mt-5 text-sm text-muted">Consultando registros do Atlas…</p>}
    {result.error && !invalidPeriod && <div className="mt-5"><ErrorBlock message={result.error.message} onRetry={result.refresh} /></div>}
    {data && <div className="mt-5 space-y-4"><p className="text-sm text-forest-950"><strong>{formatNumber(data.total)}</strong> registros encontrados no filtro. A contagem corresponde a registros, não necessariamente a eventos únicos.</p>
      {data.items.length > 0 ? <div className="overflow-x-auto rounded-xl border border-line"><table className="w-full min-w-[680px] text-left text-sm"><caption className="sr-only">Registros municipais de desastres do Atlas</caption><thead className="bg-[#edf1e9]"><tr><th className="p-3">Data do evento</th><th className="p-3">Tipo</th><th className="p-3">Situação na fonte</th><th className="p-3">Protocolo</th></tr></thead><tbody className="divide-y divide-line">{data.items.map((item) => <tr key={item.protocol}><td className="p-3">{formatDay(item.event_date)}</td><td className="p-3">{item.type}<span className="block text-xs text-muted">COBRADE {item.cobrade} · {item.group}</span></td><td className="p-3">{item.status}</td><td className="p-3"><span className="break-all">{item.protocol}</span><span className="block text-xs text-muted">Registro: {formatDay(item.registration_date)}</span></td></tr>)}</tbody></table></div> : <p className="rounded-xl bg-[#edf1e9] p-4 text-sm text-forest-900">Nenhum registro encontrado para esta seleção. Isso não comprova ausência de desastres.</p>}
      {totalPages > 1 && <nav aria-label="Páginas dos registros" className="flex flex-wrap items-center gap-3 text-sm"><button className="min-h-10 rounded-full border border-line px-4 font-semibold disabled:opacity-40" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</button><span>Página {page} de {totalPages}</span><button className="min-h-10 rounded-full border border-line px-4 font-semibold disabled:opacity-40" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>Próxima</button></nav>}
      <DataNotice>{data.source.notice} Foram retidos {formatNumber(data.source.excluded_rows)} registros da base nacional para revisão de consistência. Destes, {formatNumber(data.excluded_for_ibge_code)} têm o código deste município na planilha; o vínculo também pode precisar de revisão. A conferência não valida cientificamente a base.</DataNotice>
      {ibgeId === '3136207' && <p className="rounded-xl bg-[#edf1e9] p-4 text-sm leading-6 text-forest-900"><strong>Conferência regional independente:</strong> em 08/01/2023 às 06h UTC, a estação INMET Timóteo A511 registrou 30,6 mm em uma hora. Ela fica a aproximadamente 63 km do ponto de referência de João Monlevade; a medição não é local e não comprova o desastre ou seus danos. <a href="https://portal.inmet.gov.br/uploads/dadoshistoricos/2023.zip" target="_blank" rel="noreferrer" className="font-semibold text-water underline">Fonte: dados históricos INMET 2023</a>.</p>}
      <p className="text-sm text-muted">Fonte: <a href={data.source.source_url} target="_blank" rel="noreferrer" className="font-semibold text-water underline">{data.source.source}</a> · período {data.source.period} · {data.source.version}{data.source.source_last_modified ? ` · recurso atualizado em ${formatDay(data.source.source_last_modified.slice(0, 10))}` : ''}. A verificação automática acompanha apenas esta edição; novas edições e anos exigem revisão.</p>
    </div>}
  </section>
}
