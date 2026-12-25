import hashlib
import logging
import math
from functools import lru_cache
from pathlib import Path

import rasterio
import shapefile
from pyproj import Transformer
from rasterio.errors import RasterioError
from shapely.geometry import shape

from backend.errors import DataUnavailable
from backend.processing.local_data import MUNICIPALITIES, _crs, _shape_ready

logger = logging.getLogger(__name__)
BASE_TEMPERATURE = 'wc2.1_10m_bio_1.tif'
BASE_PRECIPITATION = 'wc2.1_10m_bio_12.tif'
FUTURE = 'wc2.1_10m_bioc_ACCESS-CM2_ssp245_2041-2060.tif'
FUTURE_2070 = 'wc2.1_10m_bioc_ACCESS-CM2_ssp245_2061-2080.tif'
FUTURE_PERIODS = {'2041-2060': FUTURE, '2061-2080': FUTURE_2070}
EXPECTED_HASHES = {
    BASE_TEMPERATURE: 'f61633ffac9d44ed220442b3f7171a06f931726668bfbe9d07d53700b257d8cf',
    BASE_PRECIPITATION: '1e823e951ace0186c6eadd7368b4d0385c8f51cc952282c0f2d640bf7790fea5',
    FUTURE: '441f932751b27032f935fe39e6bf43ba71ddcbfcc0f66c8ab622163a69648bc3',
    FUTURE_2070: '438133d45cc9888655863a6ed39f256aa491d0013c2822c02c5bc74c8f685175',
}


@lru_cache(maxsize=16)
def _sha256(path: str, size: int, mtime_ns: int) -> str:
    del size, mtime_ns
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _municipal_point(root: Path, ibge_id: str) -> tuple[float, float]:
    path = root / MUNICIPALITIES
    if not _shape_ready(path) or _crs(path).to_epsg() != 4674:
        raise DataUnavailable('Malha municipal local ausente ou sem referência SIRGAS 2000 válida.')
    try:
        with shapefile.Reader(str(path), encoding='utf-8', encodingErrors='strict') as reader:
            index = next((index for index, record in enumerate(reader.iterRecords()) if str(record['CD_MUN']).strip() == ibge_id), None)
            if index is None:
                raise DataUnavailable('Município não encontrado na malha local de 2025.')
            geometry = shape(reader.shape(index).__geo_interface__)
        if geometry.is_empty or not geometry.is_valid:
            raise DataUnavailable('Geometria municipal vazia ou inválida.')
        point = geometry.representative_point()
        longitude, latitude = Transformer.from_crs(4674, 4326, always_xy=True).transform(point.x, point.y)
        return longitude, latitude
    except (OSError, ValueError, KeyError, shapefile.ShapefileException) as exc:
        logger.exception('Não foi possível ler a malha municipal para análise climática')
        raise DataUnavailable('Não foi possível ler a geometria municipal local.') from exc


def _read_values(paths: list[Path], point: tuple[float, float]) -> list[float]:
    if any(not path.is_file() for path in paths):
        raise DataUnavailable('Arquivos climáticos WorldClim ainda não instalados. Consulte o guia de obtenção dos dados.')
    datasets = []
    try:
        for path in paths:
            stat = path.stat()
            if _sha256(str(path), stat.st_size, stat.st_mtime_ns) != EXPECTED_HASHES[path.name]:
                raise DataUnavailable('A assinatura dos arquivos climáticos não corresponde à versão verificada; consulte o guia de dados.')
            datasets.append(rasterio.open(path))
        reference = datasets[0]
        expected_resolution = 1 / 6
        for index, dataset in enumerate(datasets):
            expected_bands = 19 if index == 2 else 1
            if (dataset.crs is None or dataset.crs.to_epsg() != 4326 or dataset.count != expected_bands
                or dataset.width != 2160 or dataset.height != 1080
                or any(abs(value - expected_resolution) > 1e-8 for value in dataset.res)
                or dataset.transform != reference.transform
                or any(value != 1 for value in dataset.scales)
                or any(value != 0 for value in dataset.offsets)):
                raise DataUnavailable('Os rasters climáticos não possuem grade, bandas ou escala esperadas para esta análise.')
        values = []
        for dataset, bands in zip(datasets, ([1], [1], [1, 12]), strict=True):
            sample = next(dataset.sample([point], indexes=bands, masked=True))
            for value in sample:
                if getattr(value, 'mask', False) or not math.isfinite(float(value)):
                    raise DataUnavailable('Não há dados climáticos válidos na célula correspondente ao ponto municipal.')
                values.append(float(value))
        if any(value < -90 or value > 60 for value in (values[0], values[2])) or any(value < 0 or value > 20000 for value in (values[1], values[3])):
            raise DataUnavailable('Os valores climáticos estão fora dos limites de validação esperados.')
        return values
    except (RasterioError, OSError, ValueError, IndexError) as exc:
        logger.exception('Não foi possível ler os rasters climáticos')
        raise DataUnavailable('Arquivos climáticos ilegíveis ou incompletos; obtenha-os novamente da fonte.') from exc
    finally:
        for dataset in datasets:
            dataset.close()


def climate_projection(local_root: Path, climate_root: Path, ibge_id: str, period: str = '2041-2060') -> dict:
    future_file = FUTURE_PERIODS.get(period)
    if future_file is None:
        raise DataUnavailable('Período climático não disponível.')
    point = _municipal_point(local_root, ibge_id)
    base_temperature, base_precipitation, future_temperature, future_precipitation = _read_values(
        [climate_root / BASE_TEMPERATURE, climate_root / BASE_PRECIPITATION, climate_root / future_file], point,
    )
    return {
        'ibge_id': ibge_id,
        'location': {'longitude': point[0], 'latitude': point[1], 'method': 'Ponto interior representativo da geometria municipal; amostragem da célula de 10 minutos.'},
        'source': {'name': 'WorldClim 2.1 / CMIP6', 'historical_period': '1970–2000', 'future_period': period.replace('-', '–'), 'model': 'ACCESS-CM2', 'scenario': 'SSP2-4.5', 'resolution': '10 minutos de arco (~18,5 km de latitude)', 'url': 'https://www.worldclim.org/data/cmip6/cmip6climate.html'},
        'temperature': {'baseline_c': base_temperature, 'projected_c': future_temperature, 'change_c': future_temperature - base_temperature},
        'precipitation': {'baseline_mm_year': base_precipitation, 'projected_mm_year': future_precipitation, 'change_mm_year': future_precipitation - base_precipitation},
        'notice': 'Estimativas de uma célula e de um único modelo; não são previsão de tempo, média municipal, risco de desastre ou análise de extremos. A referência 1970–2000 não representa necessariamente o clima atual.',
    }
