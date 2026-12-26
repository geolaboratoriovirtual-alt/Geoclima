import { useEffect, useRef, useState } from 'react'
import { LoaderCircle, MapPin, Search, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { api } from '@/lib/api'
import type { Municipality, Paginated } from '@/types'

export function MunicipalitySearch({ onSelect, placeholder = 'Buscar município ou código IBGE…', autoFocus = false, label = 'Buscar município' }: {
  onSelect?: (municipality: Municipality) => void
  placeholder?: string
  autoFocus?: boolean
  label?: string
}) {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<Municipality[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(false)
  const container = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const term = query.trim()
    if (term.length < 2) { setResults([]); setOpen(false); setError(false); return }
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setLoading(true)
      setError(false)
      api<Paginated<Municipality>>(`/territories/municipios?search=${encodeURIComponent(term)}&page_size=8`, { signal: controller.signal })
        .then((response) => { setResults(response.items); setOpen(true) })
        .catch((reason: unknown) => { if (!controller.signal.aborted) { setError(true); setOpen(true); console.error(reason) } })
        .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    }, 320)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [query])

  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (!container.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const choose = (municipality: Municipality) => {
    setQuery('')
    setOpen(false)
    if (onSelect) onSelect(municipality)
    else navigate(`/municipio/${municipality.ibge_id}`)
  }

  return (
    <div ref={container} className="relative w-full">
      <Search className="pointer-events-none absolute top-1/2 left-4 h-4 w-4 -translate-y-1/2 text-muted" />
      <input
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onFocus={() => { if (results.length || error) setOpen(true) }}
        placeholder={placeholder}
        autoFocus={autoFocus}
        aria-label={label}
        className="h-11 w-full rounded-full border border-line bg-surface pr-10 pl-11 text-base text-ink shadow-[0_2px_8px_rgba(16,46,39,.03)] transition placeholder:text-muted/80 focus:border-forest-700 focus:outline-none"
      />
      {loading && <LoaderCircle className="absolute top-1/2 right-4 h-4 w-4 -translate-y-1/2 animate-spin text-forest-700" />}
      {!loading && query && <button onClick={() => setQuery('')} aria-label="Limpar busca" className="absolute top-1/2 right-2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full text-muted hover:bg-moss-100"><X className="h-4 w-4" /></button>}
      {open && (
        <div className="absolute top-[calc(100%+8px)] right-0 left-0 z-50 overflow-hidden rounded-2xl border border-line bg-white p-2 shadow-[0_18px_50px_rgba(16,46,39,.16)]">
          {error && <p className="p-4 text-sm text-alert">O catálogo do IBGE não respondeu. Tente novamente.</p>}
          {!error && results.length === 0 && !loading && <p className="p-4 text-sm text-muted">Nenhum município encontrado.</p>}
          {results.map((item) => (
            <button key={item.ibge_id} onClick={() => choose(item)} className="flex min-h-12 w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition hover:bg-moss-100">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-moss-100 text-forest-800"><MapPin className="h-4 w-4" /></span>
              <span className="min-w-0 flex-1"><span className="block truncate text-sm font-medium">{item.name} <span className="text-muted">/ {item.state}</span></span><span className="text-xs text-forest-800">IBGE {item.ibge_id} · {item.region?.name}</span></span>
            </button>
          ))}
          <div className="border-t border-line px-3 pt-2 pb-1 text-xs tracking-wide text-forest-800 uppercase">Catálogo territorial oficial · IBGE</div>
        </div>
      )}
    </div>
  )
}
