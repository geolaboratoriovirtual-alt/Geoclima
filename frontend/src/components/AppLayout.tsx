import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Activity, BarChart3, BookOpen, ChevronRight, Database, GitCompareArrows, Leaf, Map, Menu, ShieldCheck, X } from 'lucide-react'
import { Brand, BrandMark } from '@/components/Brand'
import { MunicipalitySearch } from '@/components/MunicipalitySearch'
import { useTerritory } from '@/context/TerritoryContext'

const navigation = [
  { to: '/', label: 'Visão geral', icon: Map },
  { to: '/vulnerabilidade', label: 'Vulnerabilidade', icon: Activity },
  { to: '/resiliencia', label: 'Cidades resilientes', icon: Leaf },
  { to: '/observatorio', label: 'Observatório', icon: BarChart3 },
  { to: '/central-de-dados', label: 'Central de dados', icon: Database },
]

const pageNames: Record<string, string> = {
  '/': 'Visão geral', '/vulnerabilidade': 'Vulnerabilidade climática', '/resiliencia': 'Cidades resilientes',
  '/observatorio': 'Observatório geográfico', '/central-de-dados': 'Central de dados', '/metodologia': 'Metodologia',
}

export function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()
  const { compared, removeComparison } = useTerritory()
  useEffect(() => setMenuOpen(false), [location.pathname])
  const title = location.pathname.startsWith('/municipio/') ? 'Ficha municipal' : pageNames[location.pathname] ?? 'Observatório'

  const nav = (
    <nav aria-label="Navegação principal" className="mt-8 space-y-1.5">
      <p className="mb-3 px-4 text-[9px] font-semibold tracking-[.2em] text-white/40 uppercase">Análise territorial</p>
      {navigation.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `group flex min-h-11 items-center gap-3 rounded-xl px-4 text-[13px] font-medium transition ${isActive ? 'bg-white/10 text-white shadow-[inset_3px_0_0_#b7cf9c]' : 'text-white/60 hover:bg-white/5 hover:text-white'}`}>
          <Icon className="h-[18px] w-[18px]" /><span className="flex-1">{label}</span><ChevronRight className="h-3.5 w-3.5 opacity-0 transition group-hover:opacity-60" />
        </NavLink>
      ))}
      <p className="px-4 pt-6 pb-3 text-[9px] font-semibold tracking-[.2em] text-white/40 uppercase">Ciência &amp; governança</p>
      <NavLink to="/metodologia" className={({ isActive }) => `flex min-h-11 items-center gap-3 rounded-xl px-4 text-[13px] font-medium transition ${isActive ? 'bg-white/10 text-white' : 'text-white/60 hover:bg-white/5 hover:text-white'}`}><BookOpen className="h-[18px] w-[18px]" />Metodologia</NavLink>
    </nav>
  )

  return (
    <div className="min-h-screen bg-paper">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[248px] flex-col bg-forest-950 px-4 py-6 lg:flex">
        <div className="px-3"><Brand /></div>
        <div className="scrollbar-thin flex-1 overflow-y-auto">{nav}</div>
        <div className="mx-2 rounded-2xl border border-white/10 bg-white/5 p-4">
          <div className="flex items-center gap-2 text-xs font-semibold text-moss-300"><ShieldCheck className="h-4 w-4" />Integridade dos dados</div>
          <p className="mt-2 text-[10px] leading-4 text-white/50">Fontes rastreáveis. Valores ausentes nunca são convertidos em zero.</p>
        </div>
        <p className="mt-4 px-3 text-[9px] tracking-wide text-white/30">VERSÃO INICIAL · DADOS OFICIAIS</p>
      </aside>

      <header className="sticky top-0 z-30 flex h-[68px] items-center gap-3 border-b border-line bg-paper/95 px-4 backdrop-blur md:px-7 lg:ml-[248px] lg:h-[76px] lg:px-9">
        <button onClick={() => setMenuOpen(true)} aria-label="Abrir menu" className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-forest-900 hover:bg-moss-100 lg:hidden"><Menu className="h-5 w-5" /></button>
        <div className="hidden min-w-40 md:block lg:hidden"><BrandMark className="h-9 w-9 text-forest-900" /></div>
        <div className="hidden min-w-0 flex-1 lg:block"><p className="text-[10px] tracking-wide text-muted uppercase">Observatório nacional</p><p className="truncate text-sm font-semibold text-forest-950">{title}</p></div>
        <div className="min-w-0 flex-1 lg:max-w-[430px]"><MunicipalitySearch /></div>
        <button onClick={() => navigate('/observatorio')} aria-label="Comparar municípios" className="relative hidden h-11 w-11 shrink-0 items-center justify-center rounded-full border border-line bg-surface text-forest-800 hover:bg-moss-100 sm:flex"><GitCompareArrows className="h-[18px] w-[18px]" />{compared.length > 0 && <span className="absolute -top-1 -right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-forest-900 px-1 text-[10px] font-bold text-white">{compared.length}</span>}</button>
      </header>

      <main className="px-4 pt-6 pb-28 md:px-7 lg:ml-[248px] lg:px-9 lg:pt-8 lg:pb-10"><Outlet /></main>

      <nav aria-label="Navegação móvel" className="fixed right-0 bottom-0 left-0 z-40 flex h-[70px] items-start justify-around border-t border-line bg-surface/98 px-1 pt-2 backdrop-blur lg:hidden">
        {navigation.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex min-h-12 min-w-14 flex-col items-center justify-center gap-1 rounded-lg px-1 text-[9px] font-medium ${isActive ? 'text-forest-900' : 'text-muted'}`}><Icon className="h-5 w-5" /><span className="max-w-16 truncate">{label === 'Cidades resilientes' ? 'Resiliência' : label === 'Central de dados' ? 'Dados' : label === 'Visão geral' ? 'Início' : label === 'Vulnerabilidade' ? 'Clima' : label}</span></NavLink>)}
      </nav>

      {compared.length > 0 && location.pathname !== '/observatorio' && <div className="fixed right-4 bottom-[82px] left-4 z-30 flex items-center gap-3 rounded-2xl border border-forest-700/20 bg-forest-950 p-3 text-white shadow-xl sm:right-6 sm:left-auto lg:bottom-6"><GitCompareArrows className="ml-1 h-5 w-5 shrink-0 text-moss-300" /><div className="min-w-0 flex-1"><p className="text-xs font-semibold">{compared.length} {compared.length === 1 ? 'município selecionado' : 'municípios selecionados'}</p><div className="mt-1 flex max-w-56 gap-1 overflow-hidden">{compared.map((item) => <button key={item.ibge_id} onClick={() => removeComparison(item.ibge_id)} className="truncate rounded-full bg-white/10 px-2 py-0.5 text-[9px] hover:bg-white/20">{item.name} ×</button>)}</div></div><button onClick={() => navigate('/observatorio')} className="min-h-10 rounded-full bg-moss-300 px-4 text-xs font-bold text-forest-950">Comparar</button></div>}

      {menuOpen && <div className="fixed inset-0 z-50 lg:hidden"><button className="absolute inset-0 bg-forest-950/50 backdrop-blur-sm" onClick={() => setMenuOpen(false)} aria-label="Fechar menu" /><aside className="absolute inset-y-0 left-0 w-[min(86vw,320px)] overflow-y-auto bg-forest-950 p-5 shadow-2xl page-enter"><div className="flex items-center justify-between"><Brand /><button onClick={() => setMenuOpen(false)} aria-label="Fechar menu" className="flex h-11 w-11 items-center justify-center rounded-full text-white/70 hover:bg-white/10"><X className="h-5 w-5" /></button></div>{nav}<div className="mx-2 mt-8 rounded-2xl border border-white/10 p-4 text-xs leading-5 text-white/55">Dados oficiais, metodologia aberta e ausências explicitamente identificadas.</div></aside></div>}
    </div>
  )
}
