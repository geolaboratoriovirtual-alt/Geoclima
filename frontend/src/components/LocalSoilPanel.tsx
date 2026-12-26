import { Droplets, Mountain, ThermometerSun } from 'lucide-react'
import { DataNotice, ErrorBlock, LoadingBlock } from '@/components/Feedback'
import { useAsync } from '@/lib/useAsync'
import { api } from '@/lib/api'
import type { LocalSoil } from '@/types'

const ORDER_COLORS: Record<string, string> = {
  Latossolos: '#b45f35',
  Argissolos: '#d08a52',
  Cambissolos: '#a3a855',
  Neossolos: '#e0c078',
  Gleissolos: '#6f9e8f',
  Plintossolos: '#c2856f',
  Espodossolos: '#8d7fb0',
  Nitossolos: '#8f4b3a',
  Luvissolos: '#c9a66b',
  Alissolos: '#a26a4d',
  Vertissolos: '#7d6b5d',
  Chernossolos: '#6d7f4a',
  Planossolos: '#b0b778',
  Organossolos: '#556b4f',
  Água: '#5995ad',
}

export function LocalSoilPanel({ ibgeId, available }: { ibgeId: string; available: boolean }) {
  const soil = useAsync(() => (available ? api<LocalSoil>(`/local-data/municipalities/${ibgeId}/soil`) : Promise.resolve(null)), [ibgeId, available])
  if (!available) return <DataNotice>Camada local de solos: não disponível. Isso não significa ausência de solo ou de risco.</DataNotice>
  if (soil.loading) return <LoadingBlock label="Consultando a camada local de solos…" />
  if (soil.error) return <ErrorBlock message={soil.error.message} onRetry={soil.refresh} />
  const data = soil.data?.metadata.municipality_ibge_id === ibgeId ? soil.data : null
  if (!data || !data.metadata.composition.length) return <DataNotice>Camada local de solos: não disponível para este recorte. Isso não significa ausência de solo ou de risco.</DataNotice>
  const decimal = (value: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1, minimumFractionDigits: 1 }).format(value)
  return <section className="rounded-[22px] border border-line bg-surface p-6">
    <div className="flex items-center gap-2"><Mountain className="h-5 w-5 text-forest-700" /><h2 className="font-display text-[26px] text-forest-950">Solos do município · SBCS</h2></div>
    <p className="mt-2 text-xs leading-5 text-muted">Ordens de solo segundo o Sistema Brasileiro de Classificação de Solos, recortadas para o território municipal a partir do arquivo SIGEO/IBGE fornecido.</p>
    <div className="mt-5 rounded-xl bg-[#edf1e9] p-4">
      <p className="text-[10px] font-semibold text-muted uppercase">Ordem predominante</p>
      <p className="mt-1 font-display text-2xl text-forest-950">{data.metadata.dominant_order}</p>
      <p className="mt-1 text-[10px] text-muted">{data.metadata.composition[0].dominant_class}</p>
    </div>
    <div className="mt-5 space-y-3">
      {data.metadata.composition.map((entry) => <div key={entry.order}>
        <div className="flex items-baseline justify-between gap-3 text-xs">
          <span className="font-semibold text-forest-900">{entry.order}</span>
          <span className="text-muted">{entry.share_percent == null ? 'Não disponível' : `${decimal(entry.share_percent)}% do solo mapeado`}</span>
        </div>
        <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-[#e4e9e0]">
          <div className="h-full rounded-full" style={{ width: `${Math.min(100, entry.share_percent ?? 0)}%`, backgroundColor: ORDER_COLORS[entry.order] ?? '#9b9b91' }} />
        </div>
        <p className="mt-1 text-[10px] leading-4 text-muted">Classe dominante: {entry.dominant_class}</p>
      </div>)}
    </div>
    <div className="mt-5"><DataNotice tone="warning">Composição aproximada sobre a área mapeada no recorte; o arquivo não traz .prj (o sistema de referência foi inferido como SIRGAS 2000) e a escala da fonte não foi confirmada. Não usar para projeto técnico, licenciamento ou medida oficial de área.</DataNotice></div>
    <div className="mt-5 space-y-3 border-t border-line pt-4 text-xs leading-5 text-muted">
      <p className="flex gap-2"><Droplets className="mt-0.5 h-4 w-4 shrink-0 text-water" /><span><strong className="text-forest-900">Por que o solo importa para o clima?</strong> Textura e ordem do solo influenciam a infiltração e a retenção de água: solos arenosos (ex.: Neossolos Quartzarênicos) infiltram rápido e retêm pouca água; solos muito argilosos tendem a reter mais água, porém mais lentamente. Esse contexto ajuda a ler os cenários climáticos do painel acima, mas <strong>não altera o cálculo da projeção</strong>.</span></p>
      <p className="flex gap-2"><ThermometerSun className="mt-0.5 h-4 w-4 shrink-0 text-alert" /><span><strong className="text-forest-900">Leitura combinada com as projeções:</strong> em cenários com temperaturas mais altas e chuvas mais concentradas, solos rasos ou arenosos podem acentuar estresse hídrico e escoamento superficial. Trata-se de contexto pedológico geral, não de resultado calculado para este município.</span></p>
      <p><strong className="text-forest-900">Referências para aprofundar:</strong> Santos, H. G. dos et al. <em>Sistema Brasileiro de Classificação de Solos</em> (5ª ed., Embrapa, 2018); Santos, H. G. dos et al. <em>Manual de descrição e coleta de solo no campo</em> (Embrapa, 2018). Confirmar edições disponíveis na Embrapa Solos.</p>
    </div>
  </section>
}
