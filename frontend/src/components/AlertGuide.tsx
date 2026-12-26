import { ExternalLink, ShieldAlert } from 'lucide-react'

const levels = [
  { label: 'Verde', description: 'Não atribuído', color: '#5d936d' },
  { label: 'Amarelo', description: 'Perigo potencial', color: '#dfbc52' },
  { label: 'Laranja', description: 'Perigo', color: '#df8a4c' },
  { label: 'Vermelho', description: 'Grande perigo', color: '#c75c4e' },
]

export function AlertGuide() {
  return <section aria-label="Alertas meteorológicos" className="overflow-hidden rounded-[22px] border border-[#e5d9c1] bg-[#fffaf1] shadow-[0_8px_28px_rgba(85,61,29,.07)]">
    <div className="p-6 sm:p-7">
      <div className="flex items-center gap-3"><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#f5e8cf]"><ShieldAlert className="h-5 w-5 text-[#865622]" /></span><p className="text-[11px] font-bold tracking-[.14em] text-[#865622] uppercase">Alertas meteorológicos</p></div>
      <h2 className="mt-5 font-display text-[30px] leading-tight text-forest-950">Situação não consultada</h2>
      <p className="mt-3 text-base leading-7 text-ink">Este aplicativo ainda não recebe alertas oficiais em tempo real. A ausência de informação não significa ausência de perigo.</p>
      <a href="https://avisos.inmet.gov.br/" target="_blank" rel="noreferrer" className="mt-5 inline-flex min-h-11 items-center gap-2 rounded-full bg-forest-900 px-5 text-sm font-bold text-white hover:bg-forest-800">Consultar avisos do INMET <ExternalLink className="h-4 w-4" /></a>
    </div>
    <div className="border-t border-[#e5d9c1] bg-white/60 px-6 py-5 sm:px-7" aria-label="Legenda ilustrativa, nenhuma classificação ativa">
      <p className="text-[11px] font-bold tracking-[.12em] text-forest-800 uppercase">Entenda as cores</p>
      <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">{levels.map((level) => <div key={level.label} className="flex items-start gap-2 text-sm leading-5"><span aria-hidden="true" className="mt-1 h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: level.color }} /><span><strong className="block text-forest-950">{level.label}</strong><span className="text-muted">{level.description}</span></span></div>)}</div>
      <p className="mt-4 text-sm leading-6 text-forest-800">Legenda ilustrativa, sem classificação ativa. Amarelo, laranja e vermelho correspondem às categorias do INMET; verde não confirma segurança.</p>
    </div>
  </section>
}
