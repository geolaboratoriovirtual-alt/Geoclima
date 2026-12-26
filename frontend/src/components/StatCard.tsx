import type { LucideIcon } from 'lucide-react'
import { ArrowUpRight } from 'lucide-react'

export function StatCard({ label, value, note, icon: Icon, tone = 'green' }: {
  label: string
  value: string
  note: string
  icon: LucideIcon
  tone?: 'green' | 'blue' | 'orange' | 'red'
}) {
  const tones = {
    green: 'bg-moss-100 text-forest-800',
    blue: 'bg-water-soft text-water',
    orange: 'bg-attention/10 text-attention',
    red: 'bg-alert/10 text-alert',
  }
  return (
    <article className="group rounded-2xl border border-line bg-surface p-5 shadow-[0_2px_12px_rgba(16,46,39,.025)] transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_8px_24px_rgba(16,46,39,.07)]">
      <div className="flex items-start justify-between"><span className={`flex h-9 w-9 items-center justify-center rounded-xl ${tones[tone]}`}><Icon className="h-[18px] w-[18px]" /></span><ArrowUpRight className="h-4 w-4 text-line transition group-hover:text-forest-700" /></div>
      <p className="mt-5 text-xs leading-5 font-semibold tracking-wide text-forest-800 uppercase">{label}</p>
      <p className="mt-1 font-display text-[36px] leading-none font-medium text-forest-950">{value}</p>
      <p className="mt-2 text-sm leading-5 text-forest-800">{note}</p>
    </article>
  )
}
