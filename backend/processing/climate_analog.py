import json
import logging
import math
import statistics
from functools import lru_cache
from pathlib import Path

import rasterio
from rasterio.errors import RasterioError
from rasterio.transform import from_origin

from backend.errors import DataUnavailable
from backend.processing.climate_projection import EXPECTED_HASHES, FUTURE_PERIODS, _municipal_point, _sha256
from backend.processing.local_data import MUNICIPALITIES

logger = logging.getLogger(__name__)
BANDS = (10, 11, 16, 17)
BASE_HASHES = {
    10: 'cf01e8d20c539310225f9d7af1d9e3492898f0a43c3a2ed243d42fbccbe7dc51',
    11: 'def192615646168f2651ea6ab5873ae2f51f56745de1028493eeac7be2f0b5a0',
    16: '0db333e89dce4057e23610fd3e3aa12d308b36ea14a3fb718fa513281baf1296',
    17: 'fbbbf68af8a2af5d8ec3c43c5a322e2b7f9bfc128f457274d567f08a72d7b86f',
}
CATALOG = Path('climate_analog/catalog.json')
LABELS = ('Temperatura do trimestre mais quente (°C)', 'Temperatura do trimestre mais frio (°C)', 'Precipitação do trimestre mais chuvoso (mm)', 'Precipitação do trimestre mais seco (mm)')


def checked_raster(path: Path, expected_hash: str, band_count: int):
    stat = path.stat()
    if _sha256(str(path), stat.st_size, stat.st_mtime_ns) != expected_hash:
        raise ValueError('Assinatura do raster climático divergente.')
    dataset = rasterio.open(path)
    if (dataset.crs is None or dataset.crs.to_epsg() != 4326 or dataset.count != band_count
        or dataset.width != 2160 or dataset.height != 1080
        or dataset.transform != from_origin(-180, 90, 1 / 6, 1 / 6)
        or any(value != 1 for value in dataset.scales) or any(value != 0 for value in dataset.offsets)):
        dataset.close()
        raise ValueError('Grade, bandas ou escala do raster climático incompatíveis.')
    return dataset


def shape_signature(root: Path) -> list[list]:
    path = root / MUNICIPALITIES
    return [[path.with_suffix(ext).name, path.with_suffix(ext).stat().st_size, path.with_suffix(ext).stat().st_mtime_ns] for ext in ('.shp', '.shx', '.dbf', '.prj')]


@lru_cache(maxsize=4)
def _catalog(path: str, size: int, modified_ns: int) -> dict:
    del size, modified_ns
    with open(path, encoding='utf-8') as file:
        data = json.load(file)
    if data.get('schema_version') != 2 or not isinstance(data.get('municipalities'), list):
        raise ValueError('Catálogo de análogos inválido.')
    return data


def rank_candidates(records: list[dict], target: list[float], ibge_id: str) -> tuple[list[dict], list[float]]:
    valid = [record for record in records if len(record.get('values', [])) == len(BANDS) and all(isinstance(value, (int, float)) and math.isfinite(value) for value in record['values'])]
    if len(valid) < 3:
        raise ValueError('Catálogo climático com dados insuficientes.')
    scales = [statistics.pstdev(record['values'][index] for record in valid) for index in range(len(BANDS))]
    if any(not math.isfinite(scale) or scale <= 0 for scale in scales):
        raise ValueError('Variabilidade climática insuficiente para comparação.')
    ranked = []
    for record in valid:
        if record['ibge_id'] == ibge_id:
            continue
        distance = math.sqrt(sum(((value - target[index]) / scales[index]) ** 2 for index, value in enumerate(record['values'])) / len(BANDS))
        ranked.append({**record, 'distance': distance})
    ranked.sort(key=lambda record: (record['distance'], record['ibge_id']))
    return ranked[:3], scales


def climate_analog(local_root: Path, climate_root: Path, processed_root: Path, ibge_id: str, period: str) -> dict:
    try:
        path = processed_root / CATALOG
        stat = path.stat()
        catalog = _catalog(str(path), stat.st_size, stat.st_mtime_ns)
        if catalog['shape_signature'] != shape_signature(local_root) or catalog['baseline_hashes'] != {str(key): value for key, value in BASE_HASHES.items()}:
            raise ValueError('Catálogo desatualizado em relação à malha ou aos dados climáticos.')
        future_path = climate_root / FUTURE_PERIODS[period]
        point = _municipal_point(local_root, ibge_id)
        with checked_raster(future_path, EXPECTED_HASHES[future_path.name], 19) as raster:
            sample = next(raster.sample([point], indexes=BANDS, masked=True))
            if any(getattr(value, 'mask', False) or not math.isfinite(float(value)) for value in sample):
                raise ValueError('Sem dados climáticos futuros válidos na célula selecionada.')
            target = [float(value) for value in sample]
        ranked, scales = rank_candidates(catalog['municipalities'], target, ibge_id)
        return {
            'ibge_id': ibge_id,
            'period': period,
            'baseline_period': '1970–2000',
            'model': 'ACCESS-CM2',
            'scenario': 'SSP2-4.5',
            'resolution': '10 minutos de arco',
            'variables': [{'band': band, 'name': LABELS[index], 'future': target[index], 'national_standard_deviation': scales[index]} for index, band in enumerate(BANDS)],
            'candidates': ranked,
            'catalog_municipalities': len(catalog['municipalities']),
            'skipped_municipalities': catalog['skipped_municipalities'],
            'notice': 'Busca exploratória entre municípios brasileiros na referência histórica 1970–2000, não nas condições atuais. A menor distância padronizada não garante um bom análogo; não existe limiar de qualidade validado. Uma célula por município, um modelo e um cenário; variáveis e períodos de trimestre podem ocorrer em meses diferentes. Não é previsão, risco nem recomendação de migração.',
        }
    except (OSError, ValueError, KeyError, TypeError, RasterioError, json.JSONDecodeError) as exc:
        logger.warning('Análogo climático indisponível: %s', exc)
        raise DataUnavailable('Comparação análoga indisponível ou catálogo desatualizado; consulte o guia de projeções climáticas.') from exc
