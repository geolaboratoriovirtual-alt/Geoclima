import { useState } from 'react'
import { CheckCircle2, Database, KeyRound, LoaderCircle, Play, RefreshCw, ShieldCheck } from 'lucide-react'
import { DataNotice, ErrorBlock, LoadingBlock } from '@/components/Feedback'
import { PageHeader } from '@/components/PageHeader'
import { SourceStatusPill } from '@/components/SourceStatusPill'
import { WeatherCollectionPanel } from '@/components/WeatherCollectionPanel'
import { api, collectionLogs, formatDate, runCollection, type ApiError } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'
import type { CollectionResult, DataSource } from '@/types'

export default function DataCenterPage() {
  const sources = useAsync(() => api<DataSource[]>('/sources'), [])
  const [token, setToken] = useState('')
  const [showToken, setShowToken] = useState(false)
  const [running, setRunning] = useState('')
  const [result, setResult] = useState<CollectionResult | null>(null)
  const [error, setError] = useState('')
  const [logs, setLogs] = useState<Array<Record<string, unknown>> | null>(null)
  const [loadingLogs, setLoadingLogs] = useState(false)

  const execute = async (source: string) => {
    if (!token) { setError('Informe o token administrativo para executar uma coleta. Ele será mantido apenas nesta tela.'); return }
    setRunning(source); setError(''); setResult(null)
    try { setResult(await runCollection(source, token)); sources.refresh() }
    catch (reason) { const apiError = reason as ApiError; setError(apiError.message) }
    finally { setRunning('') }
  }

  const loadLogs = async () => {
    if (!token) { setError('Informe o token administrativo para consultar o histórico protegido.'); return }
    setLoadingLogs(true); setError('')
    try { setLogs(await collectionLogs(token)) }
    catch (reason) { setLogs(null); setError(reason instanceof Error ? reason.message : 'Falha ao consultar o histórico.') }
    finally { setLoadingLogs(false) }
  }

  return (
    <div className="page-enter mx-auto max-w-[1500px]">
      <PageHeader eyebrow="Gestão e rastreabilidade" title="Central de dados" description="Acompanhe conectores, autorizações e execuções. Uma fonte só aparece como conectada após uma resposta oficial válida; falhas e pendências permanecem visíveis." actions={<button onClick={sources.refresh} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-line bg-surface px-5 text-xs font-semibold text-forest-900 hover:bg-moss-100"><RefreshCw className="h-4 w-4" />Atualizar status</button>} />

      <section className="mb-6 grid gap-4 md:grid-cols-3"><div className="rounded-[20px] bg-forest-950 p-5 text-white"><Database className="h-5 w-5 text-moss-300" /><p className="mt-4 font-display text-3xl">{sources.data?.length ?? 'Não disponível'}</p><p className="mt-1 text-xs text-white/55">fontes oficiais cadastradas</p></div><div className="rounded-[20px] border border-line bg-surface p-5"><CheckCircle2 className="h-5 w-5 text-forest-700" /><p className="mt-4 font-display text-3xl text-forest-950">{sources.data?.filter((source) => source.status === 'connected').length ?? 'Não disponível'}</p><p className="mt-1 text-xs text-muted">conexões oficiais verificadas</p></div><div className="rounded-[20px] border border-line bg-surface p-5"><KeyRound className="h-5 w-5 text-attention" /><p className="mt-4 font-display text-3xl text-forest-950">{sources.data?.filter((source) => source.requires_authorization).length ?? 'Não disponível'}</p><p className="mt-1 text-xs text-muted">fontes com autorização prevista</p></div></section>

      <section className="mb-6 rounded-[22px] border border-line bg-surface p-5 sm:p-6"><div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between"><div className="max-w-xl"><h2 className="flex items-center gap-2 text-sm font-semibold text-forest-950"><ShieldCheck className="h-4 w-4 text-forest-700" />Acesso administrativo</h2><p className="mt-2 text-xs leading-5 text-muted">O token é enviado ao backend apenas durante a execução ou consulta de logs. Não é persistido no navegador. Configure <code>ADMIN_API_TOKEN</code> no ambiente do servidor.</p></div><div className="flex w-full max-w-xl flex-col gap-2 sm:flex-row"><div className="relative flex-1"><KeyRound className="absolute top-1/2 left-4 h-4 w-4 -translate-y-1/2 text-muted" /><input type={showToken ? 'text' : 'password'} value={token} onChange={(event) => setToken(event.target.value)} autoComplete="off" placeholder="Token administrativo" aria-label="Token administrativo" className="h-11 w-full rounded-full border border-line bg-white pr-20 pl-11 text-xs outline-none focus:border-forest-700" /><button onClick={() => setShowToken((value) => !value)} className="absolute top-1/2 right-3 min-h-9 -translate-y-1/2 px-2 text-[10px] font-semibold text-forest-800">{showToken ? 'Ocultar' : 'Mostrar'}</button></div><button onClick={loadLogs} disabled={loadingLogs} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full border border-forest-900 px-5 text-xs font-semibold text-forest-900 hover:bg-moss-100 disabled:opacity-50">{loadingLogs ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Database className="h-4 w-4" />}Ver histórico</button></div></div>{error && <div className="mt-4"><ErrorBlock message={error} /></div>}{result && <div className="mt-4 rounded-xl border border-forest-700/20 bg-moss-100/60 p-4 text-xs"><p className="font-semibold text-forest-900">Execução {result.source.toUpperCase()}: {result.status === 'success' ? 'concluída' : 'parcial'}</p><p className="mt-1 leading-5 text-muted">{result.message}</p><p className="mt-2 text-forest-800">{result.records_received} registros recebidos · {result.records_persisted} persistidos</p></div>}</section>

      <WeatherCollectionPanel token={token} onComplete={sources.refresh} />

      <section><div className="mb-4"><h2 className="font-display text-[28px] text-forest-950">Conectores oficiais</h2><p className="mt-1 text-xs text-muted">Frequências e credenciais são definidas no ambiente, sem exposição ao navegador.</p></div>{sources.loading && <LoadingBlock label="Verificando situação das fontes…" />}{sources.error && <ErrorBlock message={sources.error.message} onRetry={sources.refresh} />}<div className="grid gap-4 xl:grid-cols-2">{sources.data?.map((source) => <article key={source.code} className="rounded-[20px] border border-line bg-surface p-5"><div className="flex items-start justify-between gap-3"><div><p className="text-[9px] font-bold tracking-[.16em] text-forest-700 uppercase">{source.code}</p><h3 className="mt-1 text-sm font-semibold text-forest-950">{source.name}</h3></div><SourceStatusPill status={source.status} /></div><p className="mt-3 text-xs leading-5 text-muted">{source.description}</p><div className="mt-4 grid gap-2 rounded-xl bg-[#f0f2ed] p-3 text-[10px] text-muted sm:grid-cols-2"><span>Última coleta: <strong className="font-medium text-ink">{formatDate(source.last_collection)}</strong></span><span>Configuração: <strong className="font-medium text-ink">{source.configured ? 'Definida' : 'Pendente'}</strong></span></div><details className="mt-3 text-xs"><summary className="min-h-9 cursor-pointer py-2 font-semibold text-forest-800">Procedimento de acesso</summary><p className="pb-2 leading-5 text-muted">{source.authorization_procedure}</p>{source.base_url && <a href={source.base_url} target="_blank" rel="noreferrer" className="inline-flex min-h-9 items-center text-[11px] font-semibold text-water underline underline-offset-4">Portal oficial da fonte</a>}</details>{source.last_error && <p className="mt-2 text-[11px] text-alert">{source.last_error}</p>}<div className="mt-4 flex items-center justify-between border-t border-line pt-4"><span className="text-[10px] text-muted">Execução manual protegida</span><button onClick={() => execute(source.code)} disabled={running !== '' || source.code === 'open_meteo' || source.code === 'nasa_power'} className="inline-flex min-h-10 items-center gap-2 rounded-full bg-forest-900 px-4 text-[11px] font-semibold text-white hover:bg-forest-800 disabled:opacity-50">{running === source.code ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}{running === source.code ? 'Executando' : 'Coletar agora'}</button></div></article>)}</div></section>

      {logs && <section className="mt-8 rounded-[22px] border border-line bg-surface p-6"><h2 className="font-display text-[27px] text-forest-950">Histórico de execuções</h2>{logs.length === 0 ? <p className="mt-4 text-xs text-muted">Nenhuma execução persistida.</p> : <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[680px] text-left text-xs"><thead className="bg-[#edf1e9] text-[10px] text-muted uppercase"><tr><th className="p-3">Fonte</th><th className="p-3">Status</th><th className="p-3">Início</th><th className="p-3">Recebidos</th><th className="p-3">Persistidos</th></tr></thead><tbody className="divide-y divide-line">{logs.map((log, index) => <tr key={index}><td className="p-3 font-semibold">{String(log.source_code ?? log.source ?? 'Não disponível')}</td><td className="p-3">{String(log.status ?? 'Não disponível')}</td><td className="p-3">{formatDate(String(log.started_at ?? ''))}</td><td className="p-3">{String(log.records_received ?? 'Não disponível')}</td><td className="p-3">{String(log.records_persisted ?? 'Não disponível')}</td></tr>)}</tbody></table></div>}</section>}
      <div className="mt-6"><DataNotice>Agendamento diário, semanal e horário está disponível no serviço quando <code>APP_SCHEDULER_ENABLED=true</code>. A execução manual não afirma persistência quando o banco não está configurado.</DataNotice></div>
    </div>
  )
}
