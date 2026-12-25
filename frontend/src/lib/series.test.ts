import { describe, expect, it } from 'vitest'
import { buildCompatibleSeries, indicatorKey, listIndicatorOptions } from './series'
import type { Indicator, MunicipalityDetail } from '@/types'

const municipality = (indicators: Indicator[]): MunicipalityDetail => ({
  ibge_id: '3550308', name: 'São Paulo', state: 'SP', state_ibge_id: '35', state_name: 'São Paulo', region: null,
  indicators, vulnerability_index: null, sources: [],
  data_availability: { territory: true, indicators: indicators.length > 0, vulnerability_index: false, status: 'partial', message: '' },
})

describe('séries históricas compatíveis', () => {
  it('separa indicadores, unidades, fontes e versões metodológicas', () => {
    const details = [municipality([
      { code: 'temperature', name: 'Temperatura', unit: '°C', source_code: 'inmet', methodology_version: '1', reference_year: 2020, value: 22 },
      { code: 'rain', name: 'Chuva', unit: 'mm', source_code: 'inmet', methodology_version: '1', reference_year: 2020, value: 120 },
    ])]
    const options = listIndicatorOptions(details)
    expect(options).toHaveLength(2)
    expect(buildCompatibleSeries(details, options[0].key)).toEqual([{ year: 2020, '3550308': 22 }])
  })

  it('preserva anos sem valor como nulos e não conecta médias artificiais', () => {
    const indicator = { code: 'temperature', unit: '°C', source_code: 'inmet', methodology_version: '1' }
    const details = [municipality([{ ...indicator, reference_year: 2020, value: 22 }, { ...indicator, reference_year: 2022, value: 24 }])]
    expect(buildCompatibleSeries(details, indicatorKey(indicator))).toEqual([
      { year: 2020, '3550308': 22 }, { year: 2022, '3550308': 24 },
    ])
  })

  it('não agrega observações duplicadas e incompatíveis no mesmo ano', () => {
    const indicator = { code: 'temperature', unit: '°C', source_code: 'inmet', methodology_version: '1', reference_year: 2020 }
    const details = [municipality([{ ...indicator, value: 22 }, { ...indicator, value: 30 }])]
    expect(buildCompatibleSeries(details, indicatorKey(indicator))).toEqual([{ year: 2020, '3550308': null }])
  })
})
