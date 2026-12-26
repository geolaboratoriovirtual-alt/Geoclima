import hashlib
import json
import logging
import math
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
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
POINT_CATALOG = Path(__file__).resolve().parent.parent / 'data' / 'municipal_points_2025.json'
BASE_TEMPERATURE = 'wc2.1_10m_bio_1.tif'
BASE_PRECIPITATION = 'wc2.1_10m_bio_12.tif'
FUTURE = 'wc2.1_10m_bioc_ACCESS-CM2_ssp245_2041-2060.tif'
FUTURE_2070 = 'wc2.1_10m_bioc_ACCESS-CM2_ssp245_2061-2080.tif'
FUTURE_PERIODS = {'2041-2060': FUTURE, '2061-2080': FUTURE_2070}
MODELS = ('ACCESS-CM2', 'MIROC6', 'MPI-ESM1-2-HR')
PERIODS = ('2021-2040', '2041-2060', '2061-2080')
SCENARIOS = {'ssp126': 'SSP1-2.6', 'ssp245': 'SSP2-4.5'}
BASE_MODIFIED = datetime(2019, 9, 10, 3, 24, 7, tzinfo=timezone.utc)
BASE_URL = 'https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_bio.zip'
EXPECTED_HASHES = {
    BASE_TEMPERATURE: 'f61633ffac9d44ed220442b3f7171a06f931726668bfbe9d07d53700b257d8cf',
    BASE_PRECIPITATION: '1e823e951ace0186c6eadd7368b4d0385c8f51cc952282c0f2d640bf7790fea5',
    FUTURE: '441f932751b27032f935fe39e6bf43ba71ddcbfcc0f66c8ab622163a69648bc3',
    FUTURE_2070: '438133d45cc9888655863a6ed39f256aa491d0013c2822c02c5bc74c8f685175',
    'wc2.1_10m_bioc_ACCESS-CM2_ssp126_2021-2040.tif': 'bf9d2b19d1f15b14b04df69b98c3b24c2fb2f162b20a9cb031a49a75b7ebc381',
    'wc2.1_10m_bioc_ACCESS-CM2_ssp126_2041-2060.tif': 'b58b8f1f6183a11308bb34df2f8fd5303e21b6590b664d649fb0f49a03a465c8',
    'wc2.1_10m_bioc_ACCESS-CM2_ssp126_2061-2080.tif': 'd557639d247c65fac1334d06947246a27b88e15e782663d49c2592c79853fe99',
    'wc2.1_10m_bioc_ACCESS-CM2_ssp245_2021-2040.tif': '25121c31921b94b9eed0fa24284eed9fb525b8044010af5a730dd8139ffde9a1',
    'wc2.1_10m_bioc_MIROC6_ssp126_2021-2040.tif': '59ba2bfff9674e2a8858c8521e0dec35c8ab8756d946a7b50ef2a5d4a3c4c996',
    'wc2.1_10m_bioc_MIROC6_ssp126_2041-2060.tif': '99aac9cd5a5e80197bb10ff1ca665bee66d8c2639d2e95ee8ede9191a7a71eb4',
    'wc2.1_10m_bioc_MIROC6_ssp126_2061-2080.tif': 'b229c83d43f3ff46b8b24612c0066ea0d4b6f5838f5ae2b2de9368d607dd1e64',
    'wc2.1_10m_bioc_MIROC6_ssp245_2021-2040.tif': 'fa614baa8baf3bfe0d67869845bfc19be75f1f6408119e72a37220d819433cea',
    'wc2.1_10m_bioc_MIROC6_ssp245_2041-2060.tif': '48d938f7a33eaa0a558233352ca68c8a3627a353ecc1af37642286cddd8fcf74',
    'wc2.1_10m_bioc_MIROC6_ssp245_2061-2080.tif': 'db82556e88a9d9e77d9bb22074f6f179f327dcb2b7204e4ce2cbe5b7a53cd7bb',
    'wc2.1_10m_bioc_MPI-ESM1-2-HR_ssp126_2021-2040.tif': '22b28e09918387cd65df881a30f65e13f2a0495f5129ae093c5a3110c37297ff',
    'wc2.1_10m_bioc_MPI-ESM1-2-HR_ssp126_2041-2060.tif': '4b8e24bffbc4e3ba70c4330fe3b61daf874420d45466ce80d48a735ecf4d5b27',
    'wc2.1_10m_bioc_MPI-ESM1-2-HR_ssp126_2061-2080.tif': 'c1e7a35b61650d4dc2a051d4e4b001bd8c109a476b5b1df7a4c2f3764acbff71',
    'wc2.1_10m_bioc_MPI-ESM1-2-HR_ssp245_2021-2040.tif': '6ef157f87f6773e49f426b887ed999fc32e62247d9746e69fb469d864354bd5c',
    'wc2.1_10m_bioc_MPI-ESM1-2-HR_ssp245_2041-2060.tif': '5075db909a6f400a11f6008fdcffdefab5c774a1e6f9c59e5b347a151096d1ee',
    'wc2.1_10m_bioc_MPI-ESM1-2-HR_ssp245_2061-2080.tif': 'f2d494b3dd4c506db0362f291e7057806b0789e09439ac088c660e1c01136043',
}


@lru_cache(maxsize=16)
def _sha256(path: str, size: int, mtime_ns: int) -> str:
    del size, mtime_ns
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


@lru_cache(maxsize=1)
def _point_catalog() -> dict:
    try:
        with POINT_CATALOG.open(encoding='utf-8') as file:
            catalog = json.load(file)
        if not isinstance(catalog, dict) or not isinstance(catalog.get('points'), dict):
            raise ValueError('Catálogo de pontos inválido.')
        return catalog['points']
    except (OSError, ValueError, TypeError) as exc:
        raise DataUnavailable('Malha municipal e catálogo de pontos IBGE indisponíveis.') from exc


def _municipal_point(root: Path, ibge_id: str) -> tuple[float, float]:
    path = root / MUNICIPALITIES
    if not _shape_ready(path):
        point = _point_catalog().get(ibge_id)
        if (not isinstance(point, list) or len(point) != 2
            or any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in point)
            or not -180 <= point[0] <= 180 or not -90 <= point[1] <= 90):
            raise DataUnavailable('Ponto municipal indisponível no catálogo derivado da malha IBGE 2025.')
        return float(point[0]), float(point[1])
    if _crs(path).to_epsg() != 4674:
        raise DataUnavailable('Malha municipal local sem referência SIRGAS 2000 válida.')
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
        missing = ', '.join(path.name for path in paths if not path.is_file())
        raise DataUnavailable(f'Arquivos climáticos WorldClim não instalados: {missing}. A comparação entre modelos não foi calculada.')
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


def _spread(members: list[dict], key: str) -> dict:
    values = [member[key] for member in members]
    return {'minimum': min(values), 'maximum': max(values), 'agreement': 'increase' if all(value > 0 for value in values) else 'decrease' if all(value < 0 for value in values) else 'divergent'}


def _file_metadata(path: Path, url: str, modified: datetime) -> dict:
    if not path.is_file():
        raise DataUnavailable(f'Arquivo climático WorldClim não instalado: {path.name}. A comparação entre modelos não foi calculada.')
    stat = path.stat()
    return {'file': path.name, 'sha256': EXPECTED_HASHES[path.name], 'source_url': url, 'source_modified_at': modified.date().isoformat(), 'retrieved_at': datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()}


def climate_projection(local_root: Path, climate_root: Path, ibge_id: str, period: str = '2041-2060', scenario: str = 'ssp245') -> dict:
    if period not in PERIODS or scenario not in SCENARIOS:
        raise DataUnavailable('Período ou cenário climático não disponível.')
    point = _municipal_point(local_root, ibge_id)
    members = []
    files = [_file_metadata(climate_root / name, BASE_URL, BASE_MODIFIED) for name in (BASE_TEMPERATURE, BASE_PRECIPITATION)]
    for model in MODELS:
        filename = f'wc2.1_10m_bioc_{model}_{scenario}_{period}.tif'
        base_temperature, base_precipitation, future_temperature, future_precipitation = _read_values(
            [climate_root / BASE_TEMPERATURE, climate_root / BASE_PRECIPITATION, climate_root / filename], point,
        )
        members.append({'model': model, 'temperature_c': future_temperature, 'precipitation_mm_year': future_precipitation, 'temperature_change_c': future_temperature - base_temperature, 'precipitation_change_mm_year': future_precipitation - base_precipitation})
        url = f'https://geodata.ucdavis.edu/cmip6/10m/{model}/{scenario}/{filename}'
        modified = parsedate_to_datetime({'ACCESS-CM2': 'Wed, 10 May 2023 06:00:37 GMT', 'MIROC6': 'Wed, 10 May 2023 06:03:26 GMT', 'MPI-ESM1-2-HR': 'Wed, 10 May 2023 06:03:38 GMT'}[model])
        files.append(_file_metadata(climate_root / filename, url, modified))
    reference = members[0]
    return {
        'ibge_id': ibge_id,
        'location': {'longitude': point[0], 'latitude': point[1], 'method': 'Ponto interior representativo da geometria municipal; mesma célula de 10 minutos para todos os modelos.'},
        'source': {'name': 'WorldClim 2.1 / CMIP6', 'historical_period': '1970–2000', 'future_period': period.replace('-', '–'), 'model': reference['model'], 'models': list(MODELS), 'scenario': SCENARIOS[scenario], 'scenario_code': scenario, 'resolution': '10 minutos de arco (~18,5 km de latitude)', 'url': 'https://www.worldclim.org/data/cmip6/cmip6_clim10m.html', 'methodology_version': 'geoclima-clima-v2', 'files': files, 'integrity': 'SHA-256 da cópia local conferido a cada consulta. O servidor da fonte não forneceu um checksum oficial independente.', 'retrieved_at': max(item['retrieved_at'] for item in files), 'source_modified_at': max(item['source_modified_at'] for item in files)},
        'temperature': {'baseline_c': base_temperature, 'projected_c': reference['temperature_c'], 'change_c': reference['temperature_change_c']},
        'precipitation': {'baseline_mm_year': base_precipitation, 'projected_mm_year': reference['precipitation_mm_year'], 'change_mm_year': reference['precipitation_change_mm_year']},
        'members': members,
        'uncertainty': {'model_count': len(members), 'method': 'Mínimo e máximo das diferenças entre os três modelos, sem ponderação. A faixa descreve divergência entre modelos, não intervalo de confiança ou probabilidade.', 'temperature_change_c': _spread(members, 'temperature_change_c'), 'precipitation_change_mm_year': _spread(members, 'precipitation_change_mm_year')},
        'notice': 'Estimativas de uma célula e de três modelos para um cenário; não são previsão do tempo, média municipal, risco de desastre ou análise de extremos. A referência 1970–2000 não representa necessariamente o clima atual. Conciliação com observações recentes e especialistas ainda não realizada.',
    }
