import { useState } from 'react'
import { CloudRain, ExternalLink } from 'lucide-react'
import { DataNotice } from '@/components/Feedback'
import { api } from '@/lib/api'
import { useAsync } from '@/lib/useAsync'

type Location = { ibge_id: string; longitude: number; latitude: number; method: string }

const utcDay = (offset: number) => new Date(Date.now() - offset * 86400000).toISOString().slice(0, 10)

export function CurrentClimatePanel({ ibgeId }: { ibgeId: string }) {
  const [enabled, setEnabled] = useState(false)
  const [day, setDay] = useState(() => utcDay(3))
  const [imageError, setImageError] = useState(false)
  const point = useAsync(() => enabled ? api<Location>(`/climate/municipalities/${ibgeId}/location`) : Promise.resolve(null), [enabled, ibgeId])
  const location = point.data?.ibge_id === ibgeId ? point.data : null
  const params = location ? new URLSearchParams({ service: 'WMS', request: 'GetMap', version: '1.1.1', srs: 'EPSG:4326', format: 'image/png', transparent: 'true', styles: '', width: '512', height: '320', layers: 'IMERG_Precipitation_Rate', time: day, bbox: [location.longitude - 1.6, location.latitude - 1, location.longitude + 1.6, location.latitude + 1].join(',') }) : null
  const imageUrl = params ? `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?${params}` : ''
  return <section className="rounded-[22px] border border-[#c5dedb] bg-surface p-6">
    <div className="flex items-center gap-2"><CloudRain className="h-5 w-5 text-water" /><h2 className="font-display text-[26px] text-forest-950">Observação e monitoramento · chuva por satélite</h2></div>
    <p className="mt-3 text-sm leading-6 text-forest-900">Explore uma imagem diária regional de estimativa de precipitação da NASA. Ela complementa, mas não substitui, medições de estações meteorológicas.</p>
    <button type="button" onClick={() => setEnabled(!enabled)} aria-expanded={enabled} className="mt-4 min-h-11 rounded-full bg-forest-900 px-5 text-sm font-semibold text-white hover:bg-forest-800">{enabled ? 'Ocultar imagem' : 'Consultar imagem NASA'}</button>
    {enabled && <div className="mt-5 space-y-4">
      <label className="block text-sm font-bold text-forest-900">Data solicitada <input type="date" min="2000-06-01" max={utcDay(0)} value={day} onChange={(event) => { setDay(event.target.value); setImageError(false) }} className="mt-2 block min-h-11 max-w-full rounded-lg border border-line bg-white px-3 text-sm" /></label>
      {point.loading ? <p role="status" className="text-sm text-muted">Localizando o município…</p> : point.error ? <DataNotice tone="warning">Não foi possível localizar um ponto válido para o município.</DataNotice> : location && day && <>
        <div className="relative overflow-hidden rounded-xl border border-line bg-[#e8efec]" style={{ aspectRatio: '512 / 320' }}>
          {!imageError && <img key={imageUrl} src={imageUrl} alt={`Imagem regional de precipitação IMERG solicitada para ${day}`} className="h-full w-full object-fill" onError={() => setImageError(true)} />}
          <span aria-hidden="true" className="absolute top-1/2 left-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-forest-950 shadow" />
        </div>
        {imageError && <p role="alert" className="text-sm text-alert">Não foi possível carregar a imagem da NASA. Tente outra data ou consulte a fonte diretamente.</p>}
        <p className="text-xs leading-5 text-muted">O ponto marca o interior do município, não necessariamente sua sede; a imagem mostra a região ao redor, sem limites municipais. Uma imagem vazia pode indicar ausência de dados; não conclua que não choveu.</p>
      </>}
      <DataNotice tone="warning">Imagem diária IMERG/GIBS: taxa estimada de precipitação, em mm/h, com resolução aproximada de 0,1°. Atualização da cena: não verificada pelo aplicativo. A disponibilidade e o atraso variam; a data é apenas a solicitada e não foi verificada pixel a pixel. Não representa previsão, estação local, acumulado diário ou alerta oficial.</DataNotice>
      <div className="flex flex-wrap gap-x-5 gap-y-2"><a href="https://worldview.earthdata.nasa.gov/?l=Coastlines_15m,IMERG_Precipitation_Rate" target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-water underline underline-offset-4">Abrir NASA Worldview e legenda <ExternalLink className="h-4 w-4" /></a><a href="https://avisos.inmet.gov.br/" target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-water underline underline-offset-4">Alertas oficiais INMET <ExternalLink className="h-4 w-4" /></a></div>
    </div>}
  </section>
}
