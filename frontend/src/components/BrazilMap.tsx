import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, Layers, LoaderCircle, MapPin, RotateCcw } from 'lucide-react'
import maplibregl, { LngLatBounds, Map as MapLibreMap, type GeoJSONSource, type MapLayerMouseEvent } from 'maplibre-gl'
import { useNavigate } from 'react-router-dom'
import { api } from '@/lib/api'
import type { LocalSoil, LocalVegetation, Municipality, Paginated, State, TerritoryGeoJSON } from '@/types'

const featureCode = (properties: { [name: string]: unknown } | null) => String(properties?.codarea ?? properties?.cd_geocodigo ?? properties?.id ?? '')
const featureName = (properties: { [name: string]: unknown } | null) => String(properties?.nome ?? properties?.name ?? 'Território')

const SOIL_ORDER_COLORS: Array<[string, string]> = [
  ['Latossolos', '#b45f35'],
  ['Argissolos', '#d08a52'],
  ['Cambissolos', '#a3a855'],
  ['Neossolos', '#e0c078'],
  ['Gleissolos', '#6f9e8f'],
  ['Plintossolos', '#c2856f'],
  ['Espodossolos', '#8d7fb0'],
  ['Nitossolos', '#8f4b3a'],
  ['Luvissolos', '#c9a66b'],
  ['Alissolos', '#a26a4d'],
  ['Vertissolos', '#7d6b5d'],
  ['Chernossolos', '#6d7f4a'],
  ['Planossolos', '#b0b778'],
  ['Organossolos', '#556b4f'],
  ['Água', '#5995ad'],
]

function geometryBounds(data: TerritoryGeoJSON) {
  const bounds = new LngLatBounds()
  const visit = (coordinates: unknown) => {
    if (!Array.isArray(coordinates)) return
    if (coordinates.length >= 2 && typeof coordinates[0] === 'number' && typeof coordinates[1] === 'number') {
      bounds.extend([coordinates[0], coordinates[1]])
    } else coordinates.forEach(visit)
  }
  data.features.forEach((feature) => {
    if ('coordinates' in feature.geometry) visit(feature.geometry.coordinates)
  })
  return bounds
}

export function BrazilMap({ selectedUf, onStateChange, focusMunicipality, compact = false, localVegetationAvailable = false, localSoilAvailable = false, onMunicipalitySelect }: {
  selectedUf: string | null
  onStateChange: (uf: string | null) => void
  focusMunicipality?: string
  compact?: boolean
  localVegetationAvailable?: boolean
  localSoilAvailable?: boolean
  onMunicipalitySelect?: (municipality: Municipality) => void
}) {
  const container = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MapLibreMap | null>(null)
  const navigate = useNavigate()
  const [ready, setReady] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [states, setStates] = useState<State[]>([])
  const [revision, setRevision] = useState(0)
  const [vegetationEnabled, setVegetationEnabled] = useState(false)
  const [vegetationLoading, setVegetationLoading] = useState(false)
  const [vegetationMessage, setVegetationMessage] = useState('')
  const [soilEnabled, setSoilEnabled] = useState(false)
  const [soilLoading, setSoilLoading] = useState(false)
  const [soilMessage, setSoilMessage] = useState('')

  useEffect(() => {
    api<State[]>('/territories/states').then(setStates).catch(() => setStates([]))
  }, [])

  useEffect(() => {
    if (!container.current) return
    const map = new maplibregl.Map({
      container: container.current,
      style: { version: 8, sources: {}, layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#edf1e9' } }] },
      bounds: [-74.5, -34.5, -32, 6.5],
      fitBoundsOptions: { padding: compact ? 16 : 34 },
      attributionControl: { compact: true },
      dragRotate: false,
      pitchWithRotate: false,
      maxZoom: 10,
      minZoom: 2,
    })
    mapRef.current = map
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right')
    map.on('load', () => setReady(true))
    map.on('error', (event) => { if (event.error) setError('Não foi possível renderizar a camada territorial.') })
    return () => { map.remove(); mapRef.current = null; setReady(false) }
  }, [compact])

  useEffect(() => {
    const map = mapRef.current
    if (!ready || !map) return
    let active = true
    setLoading(true)
    setError('')
    const state = states.find((item) => item.abbreviation === selectedUf)
    const path = selectedUf && state
      ? `/territories/municipalities/geojson?state=${selectedUf}`
      : '/territories/states/geojson'

    const load = async () => {
      try {
        let data: TerritoryGeoJSON
        let fromLocal = false
        const localPath = selectedUf && state
          ? `/local-data/territories/geojson?state=${selectedUf}`
          : '/local-data/territories/geojson'
        try {
          const local = await api<TerritoryGeoJSON>(localPath)
          if (local.features.length) {
            data = local
            fromLocal = true
          } else data = await api<TerritoryGeoJSON>(path)
        } catch {
          data = await api<TerritoryGeoJSON>(path)
        }
        if (!active) return
        const municipalityNames = new Map<string, string>()
        if (selectedUf && !fromLocal) {
          const first = await api<Paginated<Municipality>>(`/territories/municipios?state=${selectedUf}&page=1&page_size=500`).catch(() => null)
          if (first) {
            first.items.forEach((item) => municipalityNames.set(item.ibge_id, item.name))
            const requests = Array.from({ length: Math.max(0, first.total_pages - 1) }, (_, index) =>
              api<Paginated<Municipality>>(`/territories/municipios?state=${selectedUf}&page=${index + 2}&page_size=500`).catch(() => null),
            )
            const remaining = await Promise.all(requests)
            remaining.forEach((page) => page?.items.forEach((item) => municipalityNames.set(item.ibge_id, item.name)))
          }
        }
        if (!active) return
        data.features.forEach((feature) => {
          const code = featureCode(feature.properties)
          const territory = selectedUf ? null : states.find((item) => item.ibge_id === code)
          if (feature.properties) {
            feature.properties.nome = feature.properties.nome ?? municipalityNames.get(code) ?? territory?.name ?? 'Território'
            feature.properties.uf = feature.properties.uf ?? territory?.abbreviation ?? selectedUf ?? ''
          }
        })
        const sourceId = 'territory'
        const existing = map.getSource(sourceId) as GeoJSONSource | undefined
        if (existing) {
          existing.setData(data)
          map.setPaintProperty('territory-fill', 'fill-color', focusMunicipality ? ['case', ['==', ['get', 'codarea'], focusMunicipality], '#ed885e', '#b8d3b6'] : ['case', ['boolean', ['feature-state', 'hover'], false], '#edb768', '#99c59f'])
          map.setPaintProperty('territory-fill', 'fill-opacity', focusMunicipality ? ['case', ['==', ['get', 'codarea'], focusMunicipality], 0.95, 0.36] : 1)
          if (focusMunicipality && map.getLayer('territory-focus')) map.setFilter('territory-focus', ['==', ['get', 'codarea'], focusMunicipality])
          else if (focusMunicipality) map.addLayer({ id: 'territory-focus', type: 'line', source: sourceId, filter: ['==', ['get', 'codarea'], focusMunicipality], paint: { 'line-color': '#173f35', 'line-width': 2.5 } })
          else if (map.getLayer('territory-focus')) map.removeLayer('territory-focus')
        } else {
          map.addSource(sourceId, { type: 'geojson', data, promoteId: 'codarea' })
          map.addLayer({ id: 'territory-fill', type: 'fill', source: sourceId, paint: {
            'fill-color': focusMunicipality ? ['case', ['==', ['get', 'codarea'], focusMunicipality], '#ed885e', '#b8d3b6'] : ['case', ['boolean', ['feature-state', 'hover'], false], '#edb768', '#99c59f'],
            'fill-opacity': focusMunicipality ? ['case', ['==', ['get', 'codarea'], focusMunicipality], 0.95, 0.36] : 1,
          } })
          map.addLayer({ id: 'territory-outline', type: 'line', source: sourceId, paint: { 'line-color': '#fbfcf9', 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 0.8, 8, 1.3] } })
          if (focusMunicipality) map.addLayer({ id: 'territory-focus', type: 'line', source: sourceId, filter: ['==', ['get', 'codarea'], focusMunicipality], paint: { 'line-color': '#173f35', 'line-width': 2.5 } })
        }
        map.resize()
        if (!focusMunicipality) map.fitBounds(geometryBounds(data), { padding: compact ? 18 : 36, duration: 500, maxZoom: selectedUf ? 7 : 4.4 })
        else {
          const selected = { ...data, features: data.features.filter((feature) => featureCode(feature.properties) === focusMunicipality) }
          if (selected.features.length) map.fitBounds(geometryBounds(selected), { padding: 45, duration: 500, maxZoom: 9 })
        }
        setLoading(false)
      } catch (reason) {
        if (active) { setLoading(false); setError(reason instanceof Error ? reason.message : 'Falha ao consultar a malha territorial.') }
      }
    }
    void load()
    return () => { active = false }
  }, [ready, selectedUf, states, revision, compact, focusMunicipality])

  useEffect(() => {
    setVegetationEnabled(false)
    setVegetationMessage('')
    setSoilEnabled(false)
    setSoilMessage('')
  }, [focusMunicipality, selectedUf])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !ready || loading || !vegetationEnabled || !focusMunicipality || !localVegetationAvailable || !map.getLayer('territory-outline')) return
    let active = true
    setVegetationLoading(true)
    setVegetationMessage('')
    api<LocalVegetation>(`/local-data/municipalities/${focusMunicipality}/vegetation`).then((data) => {
      if (!active) return
      map.addSource('local-vegetation', { type: 'geojson', data })
      map.addLayer({ id: 'local-vegetation-fill', type: 'fill', source: 'local-vegetation', paint: { 'fill-color': ['match', ['get', 'group'], ['Vegetação Natural Dominante', 'Vegetação Natural Dominante em Tensão Ecológica'], '#388457', ['Área Antrópica Dominante', 'Área Antrópica Dominante em Tensão Ecológica'], '#d39350', 'Massa D´água', '#5995ad', '#9b9b91'], 'fill-opacity': 0.78 } }, 'territory-outline')
      setVegetationMessage(data.metadata.truncated || data.metadata.skipped_invalid ? 'Exibição parcial: há feições omitidas. Não interprete áreas vazias como ausência de vegetação.' : data.features.length ? 'Verde: vegetação natural dominante · Laranja: área antrópica dominante · Azul: água · Cinza: outras classes. Visualização simplificada.' : 'Nenhuma feição encontrada no recorte; isso não prova ausência de vegetação.')
    }).catch((reason: unknown) => {
      if (active) setVegetationMessage(reason instanceof Error ? reason.message : 'Não foi possível carregar a camada local.')
    }).finally(() => { if (active) setVegetationLoading(false) })
    return () => {
      active = false
      if (mapRef.current !== map) return
      if (map.getLayer('local-vegetation-fill')) map.removeLayer('local-vegetation-fill')
      if (map.getSource('local-vegetation')) map.removeSource('local-vegetation')
    }
  }, [ready, loading, vegetationEnabled, focusMunicipality, localVegetationAvailable])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !ready || loading || !soilEnabled || !focusMunicipality || !localSoilAvailable || !map.getLayer('territory-outline')) return
    let active = true
    setSoilLoading(true)
    setSoilMessage('')
    api<LocalSoil>(`/local-data/municipalities/${focusMunicipality}/soil`).then((data) => {
      if (!active) return
      map.addSource('local-soil', { type: 'geojson', data })
      const colorExpression = ['match', ['get', 'order'], ...SOIL_ORDER_COLORS.flat(), '#9b9b91']
      map.addLayer({
        id: 'local-soil-fill',
        type: 'fill',
        source: 'local-soil',
        paint: {
          'fill-color': colorExpression as never,
          'fill-opacity': 0.8,
        },
      }, 'territory-outline')
      setSoilMessage(data.metadata.truncated || data.metadata.skipped_invalid
        ? 'Exibição parcial: há feições omitidas. Não interprete áreas vazias como ausência de solo mapeado.'
        : data.features.length
          ? 'Cores por ordem de solo (SBCS); a composição percentual aproximada está na ficha do município. Visualização simplificada.'
          : 'Nenhuma feição de solo no recorte; isso não prova ausência de solos mapeados.')
    }).catch((reason: unknown) => {
      if (active) setSoilMessage(reason instanceof Error ? reason.message : 'Não foi possível carregar a camada local de solos.')
    }).finally(() => { if (active) setSoilLoading(false) })
    return () => {
      active = false
      if (mapRef.current !== map) return
      if (map.getLayer('local-soil-fill')) map.removeLayer('local-soil-fill')
      if (map.getSource('local-soil')) map.removeSource('local-soil')
    }
  }, [ready, loading, soilEnabled, focusMunicipality, localSoilAvailable])

  useEffect(() => {
    const map = mapRef.current
    if (!ready || !map || loading || !map.getLayer('territory-fill')) return
    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10 })
    let hovered: string | number | undefined
    const move = (event: MapLayerMouseEvent) => {
      const feature = event.features?.[0]
      if (!feature) return
      map.getCanvas().style.cursor = 'pointer'
      if (hovered !== undefined) map.setFeatureState({ source: 'territory', id: hovered }, { hover: false })
      hovered = feature.id
      if (hovered !== undefined) map.setFeatureState({ source: 'territory', id: hovered }, { hover: true })
      const content = document.createElement('div')
      const title = document.createElement('strong')
      title.textContent = featureName(feature.properties)
      const code = document.createElement('div')
      code.style.cssText = 'margin-top:3px;color:#69756f'
      code.textContent = `IBGE ${featureCode(feature.properties)}`
      content.append(title, code)
      popup.setLngLat(event.lngLat).setDOMContent(content).addTo(map)
    }
    const leave = () => {
      map.getCanvas().style.cursor = ''
      popup.remove()
      if (hovered !== undefined) map.setFeatureState({ source: 'territory', id: hovered }, { hover: false })
      hovered = undefined
    }
    const click = (event: MapLayerMouseEvent) => {
      const feature = event.features?.[0]
      if (!feature) return
      const code = featureCode(feature.properties)
      if (!selectedUf) {
        const state = states.find((item) => item.ibge_id === code)
        if (state) onStateChange(state.abbreviation)
      } else if (/^\d{7}$/.test(code)) {
        const state = states.find((item) => item.abbreviation === selectedUf)
        const municipality: Municipality = { ibge_id: code, name: featureName(feature.properties), state: selectedUf, state_ibge_id: state?.ibge_id ?? '', state_name: state?.name ?? '', region: state?.region ?? null }
        if (onMunicipalitySelect) onMunicipalitySelect(municipality)
        else navigate(`/municipio/${municipality.ibge_id}`)
      }
    }
    map.on('mousemove', 'territory-fill', move)
    map.on('mouseleave', 'territory-fill', leave)
    map.on('click', 'territory-fill', click)
    return () => {
      popup.remove()
      map.off('mousemove', 'territory-fill', move)
      map.off('mouseleave', 'territory-fill', leave)
      map.off('click', 'territory-fill', click)
    }
  }, [ready, selectedUf, states, loading, navigate, onStateChange, focusMunicipality, onMunicipalitySelect])

  return (
    <div className={`relative overflow-hidden rounded-2xl bg-[#edf1e9] ${compact ? 'h-full min-h-64' : 'h-[420px] sm:h-[520px] lg:h-[590px]'}`}>
      <div ref={container} style={{ position: 'absolute', inset: 0, zIndex: 0 }} aria-label={selectedUf ? `Mapa dos municípios de ${selectedUf}` : 'Mapa dos estados brasileiros'} />
      <div className="pointer-events-none absolute top-4 left-4 z-10 flex items-center gap-2 rounded-full border border-white/70 bg-white/90 px-3 py-2 text-[10px] font-semibold text-forest-900 shadow-sm backdrop-blur"><Layers className="h-3.5 w-3.5" />{selectedUf ? `Municípios · ${selectedUf}` : 'Estados · Brasil'}</div>
      {selectedUf && <button onClick={() => onStateChange(null)} className="absolute top-4 right-4 z-10 flex min-h-10 items-center gap-2 rounded-full border border-line bg-white/95 px-4 text-[11px] font-semibold text-forest-900 shadow-sm hover:bg-moss-100"><ArrowLeft className="h-3.5 w-3.5" />Ver Brasil</button>}
      {loading && <div className="absolute inset-0 z-10 flex items-center justify-center bg-[#edf1e9]/80 backdrop-blur-[2px]"><div className="flex items-center gap-2 rounded-full bg-white px-4 py-3 text-xs font-medium text-forest-900 shadow-md"><LoaderCircle className="h-4 w-4 animate-spin" />Carregando malha oficial</div></div>}
      {error && !loading && <div className="absolute inset-x-4 bottom-4 z-10 rounded-xl border border-alert/20 bg-white p-4 text-xs text-alert shadow-lg"><p>{error}</p><button onClick={() => setRevision((value) => value + 1)} className="mt-3 inline-flex min-h-9 items-center gap-2 rounded-full bg-forest-900 px-4 font-semibold text-white"><RotateCcw className="h-3.5 w-3.5" />Tentar novamente</button></div>}
      {focusMunicipality && (localVegetationAvailable || localSoilAvailable) && <div className="absolute bottom-4 left-4 z-10 flex max-w-[calc(100%-90px)] flex-col items-start gap-2">
        {localVegetationAvailable && <div><button onClick={() => setVegetationEnabled((value) => !value)} aria-pressed={vegetationEnabled} className="inline-flex min-h-10 items-center gap-2 rounded-full border border-line bg-white px-4 text-[11px] font-semibold text-forest-900 shadow-sm hover:bg-moss-100"><Layers className="h-4 w-4" />{vegetationLoading ? 'Carregando vegetação…' : vegetationEnabled ? 'Ocultar vegetação e uso' : 'Mostrar vegetação e uso'}</button>{vegetationEnabled && vegetationMessage && <p role="status" className="mt-2 rounded-lg bg-white/95 p-2 text-[10px] leading-4 text-forest-900 shadow-sm">{vegetationMessage}</p>}</div>}
        {localSoilAvailable && <div><button onClick={() => setSoilEnabled((value) => !value)} aria-pressed={soilEnabled} className="inline-flex min-h-10 items-center gap-2 rounded-full border border-line bg-white px-4 text-[11px] font-semibold text-forest-900 shadow-sm hover:bg-moss-100"><Layers className="h-4 w-4" />{soilLoading ? 'Carregando solos…' : soilEnabled ? 'Ocultar solos (SBCS)' : 'Mostrar solos (SBCS)'}</button>{soilEnabled && soilMessage && <p role="status" className="mt-2 max-w-[280px] rounded-lg bg-white/95 p-2 text-[10px] leading-4 text-forest-900 shadow-sm">{soilMessage}</p>}</div>}
      </div>}
      {!focusMunicipality && !loading && !error && <div className="pointer-events-none absolute bottom-4 left-4 z-10 flex items-center gap-2 rounded-lg bg-white/90 px-3 py-2 text-[9px] text-muted shadow-sm"><MapPin className="h-3 w-3" />{selectedUf ? onMunicipalitySelect ? 'Selecione um município para ver o cenário' : 'Selecione um município para abrir sua ficha' : 'Selecione um estado para detalhar os municípios'}</div>}
    </div>
  )
}
