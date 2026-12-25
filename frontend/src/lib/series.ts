import type { Indicator, MunicipalityDetail } from '@/types'

export interface IndicatorOption { key: string; label: string }

export function indicatorKey(indicator: Indicator): string {
  return `${indicator.code}|${indicator.source_code ?? ''}|${indicator.unit ?? ''}|${String(indicator.methodology_version ?? '')}`
}

export function listIndicatorOptions(details: MunicipalityDetail[]): IndicatorOption[] {
  const options = new Map<string, IndicatorOption>()
  details.forEach((detail) => detail.indicators.forEach((indicator) => {
    if (!indicator.code) return
    const key = indicatorKey(indicator)
    options.set(key, {
      key,
      label: `${indicator.name ?? indicator.code}${indicator.unit ? ` (${indicator.unit})` : ''} · ${indicator.source_code ?? 'fonte não informada'}`,
    })
  }))
  return [...options.values()]
}

export function buildCompatibleSeries(details: MunicipalityDetail[], selectedKey: string): Array<Record<string, number | null>> {
  if (!selectedKey) return []
  const years = new Set<number>()
  details.forEach((detail) => detail.indicators.forEach((indicator) => {
    if (indicatorKey(indicator) === selectedKey && typeof indicator.reference_year === 'number' && typeof indicator.value === 'number') years.add(indicator.reference_year)
  }))
  return [...years].sort().map((year) => {
    const row: Record<string, number | null> = { year }
    details.forEach((detail) => {
      const values = detail.indicators.filter((indicator) => indicatorKey(indicator) === selectedKey && indicator.reference_year === year && typeof indicator.value === 'number')
      row[detail.ibge_id] = values.length === 1 ? Number(values[0].value) : null
    })
    return row
  })
}
