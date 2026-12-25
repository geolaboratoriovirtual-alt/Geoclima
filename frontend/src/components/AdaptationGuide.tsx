import { BookOpen, Droplets, ExternalLink, HeartHandshake, Leaf, Trees } from 'lucide-react'
import { AlertGuide } from '@/components/AlertGuide'

const measures = [
  { icon: Trees, number: '01', title: 'Mais sombra e arborização', detail: 'Avaliar espécies nativas, cobertura de copas e manutenção, com prioridade definida por estudos de calor e população exposta.', needs: 'Mapas locais de calor, copas e exposição.' },
  { icon: Droplets, number: '02', title: 'Acolher a água da chuva', detail: 'Estudar jardins de chuva, pavimentos permeáveis e áreas de retenção onde forem tecnicamente adequados.', needs: 'Drenagem, solo, declividade e manchas de inundação válidos.' },
  { icon: Leaf, number: '03', title: 'Cuidar da vegetação e dos rios', detail: 'Investigar recuperação de matas ciliares, áreas verdes e corredores ecológicos com espécies adequadas ao local.', needs: 'Metadados da vegetação e hidrografia validados.' },
  { icon: HeartHandshake, number: '04', title: 'Preparar e proteger as pessoas', detail: 'Planejar acesso a espaços frescos, água e comunicação de emergência junto às comunidades e à Defesa Civil.', needs: 'Dados sociais, serviços e rotas validados.' },
]

const references = [
  { type: 'Manual · MMA, 2025', title: 'Soluções baseadas na natureza nos municípios brasileiros', url: 'https://www.gov.br/mma/pt-br/centrais-de-conteudo/publicacoes/qualidade-ambiental-e-meio-ambiente-urbano/aplicabilidade-sbn-municipios-brasileiros.pdf' },
  { type: 'Livro · Fruehauf, 2024', title: 'Pluralismo na paisagem do município de São Paulo e soluções baseadas na natureza', url: 'https://arquivos.pedroejoaoeditores.com.br/wp-content/uploads/2024/12/03163359/EBOOK_Pluralismo-na-Paisagem-do-Municipio-de-Sao-Paulo-%E2%80%93-SP.pdf' },
  { type: 'Tese · Fruehauf, USP, 2024', title: 'Intervenções na paisagem para implantação de uma infraestrutura verde', url: 'https://www.teses.usp.br/teses/disponiveis/11/11150/tde-07102024-083936/publico/Amanda_Lombardo_Fruehauf_versao_revisada.pdf' },
  { type: 'Relatório científico · IPCC, 2022', title: 'Cidades, assentamentos e infraestrutura essencial (em inglês)', url: 'https://www.ipcc.ch/report/ar6/wg2/chapter/chapter-6/' },
]

function TerritoryIllustration() {
  return <svg aria-hidden="true" viewBox="0 0 400 175" className="h-auto w-full max-w-[400px]">
    <circle cx="317" cy="40" r="25" fill="#efd699" />
    <path d="M0 122 Q68 78 135 112 T275 105 T400 100 V175 H0Z" fill="#c4d9bd" />
    <path d="M0 143 Q90 105 180 140 T400 122 V175 H0Z" fill="#88ac93" />
    <path d="M0 157 Q85 128 166 156 T400 145 V175 H0Z" fill="#d6e8d8" />
    <path d="M243 175 Q251 154 301 147 T400 133 V175Z" fill="#a8ced0" />
    <path d="M52 141 V95 M37 142 H67 M136 141 V84 M118 141 H154 M347 130 V86" stroke="#426d58" strokeWidth="7" strokeLinecap="round" />
    <circle cx="52" cy="89" r="24" fill="#4c8060" /><circle cx="136" cy="77" r="31" fill="#386e51" /><circle cx="347" cy="80" r="24" fill="#5f946f" />
    <path d="M177 118 V84 L207 63 L237 84 V118Z" fill="#f5eee0" /><path d="M170 85 L207 57 L244 85" fill="none" stroke="#ba795f" strokeWidth="7" strokeLinejoin="round" /><path d="M201 118 V96 H214 V118" fill="#7b9d87" />
    <path d="M262 127 C269 116 277 116 283 127 M285 130 C292 117 301 117 309 129" fill="none" stroke="#426d58" strokeWidth="4" strokeLinecap="round" />
  </svg>
}

export function AdaptationGuide() {
  return <div className="space-y-5">
    <section className="overflow-hidden rounded-[24px] border border-[#cfddca] bg-[#f4f8ef] shadow-[0_8px_28px_rgba(30,74,47,.06)]">
      <div className="grid items-end gap-2 bg-[#e7f0e1] px-6 pt-7 sm:px-8 lg:grid-cols-[1fr_340px]"><div className="pb-5"><p className="text-[11px] font-bold tracking-[.16em] text-forest-700 uppercase">Adaptação · ponto de partida</p><h2 className="mt-3 font-display text-[34px] leading-tight text-forest-950 sm:text-[40px]">Como cuidar do território?</h2><p className="mt-3 max-w-2xl text-sm leading-6 text-forest-800">Conheça caminhos para cuidar das pessoas, da água e da natureza enquanto planejamos cidades mais resilientes.</p></div><div className="flex justify-center lg:justify-end"><TerritoryIllustration /></div></div>
      <div className="p-6 sm:p-8"><p className="max-w-3xl text-sm leading-6 text-muted">Ideias gerais para investigação, não recomendações nem prioridades calculadas para este município. Os dados atuais não demonstram declínio ambiental ou risco local.</p>
        <div className="mt-6 grid gap-3 sm:grid-cols-2">{measures.map(({ icon: Icon, number, title, detail, needs }) => <article key={title} className="rounded-2xl border border-[#d9e6d5] bg-white p-5"><div className="flex items-center justify-between"><span className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#e7f1e3] text-forest-700"><Icon className="h-5 w-5" /></span><span className="font-display text-xl text-[#a3bba0]">{number}</span></div><h3 className="mt-4 font-display text-[23px] leading-tight text-forest-950">{title}</h3><p className="mt-3 text-sm leading-6 text-ink">{detail}</p><p className="mt-4 border-t border-line pt-3 text-xs leading-5 text-muted"><strong>Para avaliar:</strong> {needs}</p></article>)}</div>
        <p className="mt-5 text-xs leading-5 text-muted">Qualquer intervenção requer dados locais, participação comunitária, vistoria, projeto técnico e análise das condições legais e fundiárias.</p>
        <div className="mt-7 rounded-2xl bg-[#e8f0e5] p-5 sm:p-6"><div className="flex items-center gap-3"><BookOpen className="h-5 w-5 text-forest-700" /><h3 className="font-display text-[25px] text-forest-950">Para ler e se inspirar</h3></div><p className="mt-2 text-xs leading-5 text-muted">Pesquisas e guias para aprofundar o planejamento; resultados de outros lugares não substituem estudos locais.</p><div className="mt-4 grid gap-3 sm:grid-cols-2">{references.map((reference) => <a key={reference.url} href={reference.url} target="_blank" rel="noreferrer" className="group rounded-xl bg-white p-4 hover:bg-[#f8fbf6]"><span className="block text-[10px] font-bold tracking-wide text-forest-700 uppercase">{reference.type}</span><span className="mt-2 flex items-start justify-between gap-2 text-sm font-semibold leading-5 text-forest-950">{reference.title}<ExternalLink className="mt-0.5 h-4 w-4 shrink-0 text-forest-700" /></span></a>)}</div></div>
      </div>
    </section>
    <AlertGuide />
  </div>
}
