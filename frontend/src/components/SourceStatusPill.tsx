import type { SourceStatus } from '@/types'

const labels: Record<SourceStatus, string> = {
  connected: 'Conectado',
  authorization_required: 'Requer autorização',
  untested: 'Não configurado',
  error: 'Falha na fonte',
}
const styles: Record<SourceStatus, string> = {
  connected: 'bg-moss-100 text-forest-800',
  authorization_required: 'bg-attention/10 text-[#8e591f]',
  untested: 'bg-[#edf0eb] text-muted',
  error: 'bg-alert/10 text-alert',
}
export function SourceStatusPill({ status }: { status: SourceStatus }) {
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-semibold whitespace-nowrap ${styles[status]}`}><span className="h-1.5 w-1.5 rounded-full bg-current" />{labels[status]}</span>
}
