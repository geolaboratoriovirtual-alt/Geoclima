import { StrictMode } from 'react'

export function BrandMark({ className = 'h-10 w-10' }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" aria-hidden="true">
      <path d="M24 3.5 42 14v20L24 44.5 6 34V14L24 3.5Z" stroke="currentColor" strokeWidth="1.5" />
      <path d="M24 10v28M12 17l24 14M36 17 12 31" stroke="currentColor" strokeWidth="1" opacity=".45" />
      <path d="M24 13c-1 8-8 9-8 16a8 8 0 0 0 16 0c0-7-7-8-8-16Z" fill="currentColor" />
      <path d="M24 21v15" stroke="#173f35" strokeWidth="1.5" />
    </svg>
  )
}

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <BrandMark className="h-11 w-11 shrink-0 text-moss-300" />
      {!compact && <div>
        <div className="font-display text-[21px] leading-[1.02] text-white">Observatório</div>
        <div className="mt-1 text-[9px] font-semibold tracking-[.18em] text-moss-300 uppercase">Clima &amp; território</div>
      </div>}
    </div>
  )
}

export const brandStrictMode = StrictMode
