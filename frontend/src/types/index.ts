import type { FeatureCollection, Geometry, GeoJsonProperties } from 'geojson'

export interface Region { id: number; name: string; abbreviation: string }
export interface State {
  ibge_id: string
  name: string
  abbreviation: string
  region: Region | null
}
export interface Municipality {
  ibge_id: string
  name: string
  state: string
  state_ibge_id: string
  state_name: string
  region: Region | null
}
export interface Paginated<T> {
  items: T[]
  page: number
  page_size: number
  total: number
  total_pages: number
}
export interface Indicator {
  code?: string
  name?: string
  value?: number | null
  unit?: string | null
  reference_year?: number | null
  source_code?: string
  source_name?: string
  [key: string]: unknown
}
export interface MunicipalityDetail extends Municipality {
  indicators: Indicator[]
  vulnerability_index: Record<string, unknown> | null
  sources: Array<{ code: string; name: string; url?: string }>
  data_availability: {
    territory: boolean
    indicators: boolean
    vulnerability_index: boolean
    status: string
    message: string
  }
}
export interface NasaProjectionCoverage {
  available: number
  unavailable: number | null
  total: number | null
  scope: 'national' | 'pilot'
  source: string
  scenario: string
  future_period: string
  generated_at: string
}
export interface DashboardSummary {
  municipalities_with_data: number | null
  total_municipalities: number | null
  climate_events: number | null
  priority_areas: number | null
  last_update: string | null
  coverage: { status?: string; ratio?: number | null; message?: string; [key: string]: unknown }
  sources: { registered?: number; status?: string; [key: string]: unknown }
}
export type SourceStatus = 'connected' | 'partial' | 'authorization_required' | 'untested' | 'error'
export interface DataSource {
  code: string
  name: string
  description: string
  base_url: string | null
  configured: boolean
  requires_authorization: boolean
  authorization_procedure: string
  status: SourceStatus
  last_collection: string | null
  last_error: string | null
}
export interface CollectionResult {
  source: string
  status: 'success' | 'partial'
  started_at: string
  finished_at: string
  records_received: number
  records_persisted: number
  persisted: boolean
  message: string
  details: Record<string, unknown>
}
export interface LocalTerritoryData {
  ibge_id: string
  population: { value: number; reference_date: string; source: string; file: string; note_marker: string | null; note: string | null } | null
  area: { value_km2: number; reference_year: number; source: string; file: string } | null
  density: { value_per_km2: number; method: string } | null
  vegetation_available: boolean
  soil_available: boolean
  quality_checks: Array<{ dataset: string; origin: string; date: string; resolution: string; spatial_compatibility: string; status: string }>
  warnings: string[]
}

export interface LocalVegetation extends FeatureCollection<Geometry, GeoJsonProperties> {
  metadata: { source: string; municipality_ibge_id: string; truncated: boolean; skipped_invalid: number; message: string }
}

export interface SoilCompositionEntry {
  order: string
  share_percent: number | null
  dominant_class: string
}

export interface LocalSoil extends FeatureCollection<Geometry, GeoJsonProperties> {
  metadata: {
    source: string
    municipality_ibge_id: string
    truncated: boolean
    skipped_invalid: number
    message: string
    crs_inferred: boolean
    crs_note: string
    composition: SoilCompositionEntry[]
    dominant_order: string | null
  }
}

export type TerritoryGeoJSON = FeatureCollection<Geometry, GeoJsonProperties>
