import type { ReactNode } from 'react'

export function PageHeader({ eyebrow, title, description, actions }: {
  eyebrow: string
  title: string
  description: string
  actions?: ReactNode
}) {
  return (
    <header className="mb-6 flex flex-col justify-between gap-5 lg:mb-8 lg:flex-row lg:items-end">
      <div className="max-w-3xl">
        <p className="mb-2 text-[10px] font-bold tracking-[.18em] text-forest-700 uppercase">{eyebrow}</p>
        <h1 className="font-display text-[34px] leading-[1.08] font-medium text-forest-950 sm:text-[42px]">{title}</h1>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-muted">{description}</p>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
    </header>
  )
}
