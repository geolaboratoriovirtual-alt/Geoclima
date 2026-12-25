import { Database, Info, LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'

export function LoadingBlock({ label = 'Consultando dados oficiais…' }: { label?: string }) {
  return <div className="flex min-h-36 items-center justify-center gap-3 rounded-2xl border border-line bg-surface text-sm text-muted"><LoaderCircle className="h-5 w-5 animate-spin text-forest-700" />{label}</div>
}

export function ErrorBlock({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div role="alert" className="rounded-2xl border border-alert/20 bg-alert/5 p-5 text-sm text-ink"><p className="font-semibold text-alert">Não foi possível obter os dados</p><p className="mt-1 leading-5 text-muted">{message}</p>{onRetry && <button onClick={onRetry} className="mt-4 min-h-11 rounded-full bg-forest-900 px-5 text-xs font-semibold text-white hover:bg-forest-800">Tentar novamente</button>}</div>
}

export function EmptyState({ title, description, icon, action }: { title: string; description: string; icon?: ReactNode; action?: ReactNode }) {
  return <div className="data-empty-pattern flex min-h-44 flex-col items-center justify-center rounded-2xl border border-dashed border-line bg-surface/70 p-7 text-center"><div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-moss-100 text-forest-700">{icon ?? <Database className="h-5 w-5" />}</div><h3 className="text-sm font-semibold text-forest-950">{title}</h3><p className="mt-2 max-w-md text-xs leading-5 text-muted">{description}</p>{action && <div className="mt-4">{action}</div>}</div>
}

export function DataNotice({ children, tone = 'info' }: { children: ReactNode; tone?: 'info' | 'warning' }) {
  return <div className={`flex gap-3 rounded-xl border p-4 text-xs leading-5 ${tone === 'warning' ? 'border-attention/25 bg-attention/5 text-[#79501f]' : 'border-water/15 bg-water-soft/60 text-[#315f70]'}`}><Info className="mt-0.5 h-4 w-4 shrink-0" /><div>{children}</div></div>
}
