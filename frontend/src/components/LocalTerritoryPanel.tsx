import { Layers, Leaf } from 'lucide-react'
import { DataNotice, ErrorBlock, LoadingBlock } from '@/components/Feedback'
import { formatNumber } from '@/lib/api'
import type { LocalTerritoryData } from '@/types'

export function LocalTerritoryPanel({ data, loading, error, onRetry }: {
  data: LocalTerritoryData | null
  loading: boolean
  error: Error | null
  onRetry: () => void
}) {
  if (loading) return <LoadingBlock label="Consultando arquivos locais…" />
  if (error) return <ErrorBlock message={error.message} onRetry={onRetry} />
  if (!data) return null
  const decimal = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(value)
  return <section className="rounded-[22px] border border-line bg-surface p-6">
    <div className="flex items-center gap-2"><Layers className="h-5 w-5 text-forest-700" /><h2 className="font-display text-[26px] text-forest-950">Dados locais do território</h2></div>
    <p className="mt-2 text-xs leading-5 text-muted">Consulta aos arquivos fornecidos, separada dos indicadores persistidos. Os originais não são alterados.</p>
    <div className="mt-5 grid gap-3 sm:grid-cols-3">
      <div className="rounded-xl bg-[#edf1e9] p-4"><p className="text-[10px] font-semibold text-muted uppercase">População estimada · 2026</p><p className="mt-2 font-display text-2xl text-forest-950">{formatNumber(data.population?.value)}</p><p className="mt-1 text-[10px] text-muted">Referência: 1º de julho de 2026</p></div>
      <div className="rounded-xl bg-[#edf1e9] p-4"><p className="text-[10px] font-semibold text-muted uppercase">Área territorial · 2025</p><p className="mt-2 font-display text-2xl text-forest-950">{data.area ? `${decimal(data.area.value_km2)} km²` : 'Não disponível'}</p><p className="mt-1 text-[10px] text-muted">Malha municipal local do IBGE</p></div>
      <div className="rounded-xl bg-[#edf1e9] p-4"><p className="text-[10px] font-semibold text-muted uppercase">Densidade calculada</p><p className="mt-2 font-display text-2xl text-forest-950">{data.density ? `${decimal(data.density.value_per_km2)} hab./km²` : 'Não disponível'}</p><p className="mt-1 text-[10px] text-muted">Estimativa de 2026 / área de 2025</p></div>
    </div>
    {data.population?.note_marker && <div className="mt-4"><DataNotice tone="warning"><strong>Nota da planilha {data.population.note_marker}:</strong> {data.population.note ?? 'A referência foi encontrada, mas o texto da nota não foi localizado; consulte o arquivo original.'}</DataNotice></div>}
    {data.warnings.map((warning) => <p key={warning} className="mt-3 text-xs text-alert">{warning}</p>)}
    <details className="mt-5 rounded-xl border border-line bg-[#f7faf5] p-4"><summary className="cursor-pointer text-sm font-bold text-forest-950">Origem, data e compatibilidade espacial</summary><div className="mt-4 space-y-4">{data.quality_checks.map((item) => <article key={item.dataset} className="border-t border-line pt-3 text-sm leading-6 text-forest-900"><h3><strong>{item.dataset}:</strong> {item.status}</h3><p>Origem: {item.origin} · Data: {item.date}</p><p>Resolução/escala: {item.resolution}</p><p>Compatibilidade espacial: {item.spatial_compatibility}</p></article>)}<p className="rounded-xl bg-[#fff6e5] p-3 text-sm leading-6 text-[#654a22]">Estes arquivos ajudam a escolher áreas para investigação, mas não substituem vistoria nem estudo de engenharia. “Não disponível” não significa zero.</p></div></details>
    <div className="mt-5 space-y-3 border-t border-line pt-4 text-xs leading-5 text-muted">
      <p><strong className="text-forest-900">Fontes locais:</strong> {data.population?.file ?? 'planilha indisponível'} e {data.area?.file ?? 'malha indisponível'}. A população é estimativa, não contagem censitária; a densidade combina anos diferentes e não é a densidade do Censo 2022.</p>
      <p className="flex gap-2"><Leaf className="mt-0.5 h-4 w-4 shrink-0 text-forest-700" /><span>{data.vegetation_available ? 'A camada local de vegetação e uso está disponível no botão do mapa acima. As classes incluem áreas naturais e antrópicas; ano, escala e licença ainda precisam de confirmação.' : 'Camada local de vegetação indisponível ou incompleta neste ambiente.'}</span></p>
      <p><strong className="text-forest-900">Inundação e ruas:</strong> os KMZ examinados trazem imagens de serviços, não dados vetoriais analisáveis; as imagens observadas de inundação e logradouros estavam transparentes. Isso não indica ausência de inundações ou ruas.</p>
      <p><strong className="text-forest-900">Solo:</strong> {data.soil_available ? 'a camada de solos (SIGEO/IBGE, classificação SBCS) está disponível: botão "Mostrar solos (SBCS)" no mapa acima e composição aproximada na ficha. O arquivo não possui .prj — o sistema de referência foi inferido como SIRGAS 2000 e a escala da fonte não foi confirmada.' : 'o Shapefile examinado não possui arquivo de projeção .prj; não será sobreposto até que o sistema de referência seja confirmado.'}</p>
    </div>
  </section>
}
