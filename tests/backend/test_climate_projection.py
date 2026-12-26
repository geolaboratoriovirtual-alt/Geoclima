import hashlib
from pathlib import Path

import numpy as np
import pytest
import rasterio
import shapefile
from fastapi.testclient import TestClient
from pyproj import CRS
from rasterio.transform import from_origin
from rasterio.windows import Window

from backend.config import Settings
from backend.main import create_app
from backend.processing import climate_projection as climate
from backend.processing.local_data import MUNICIPALITIES


def raster(path: Path, bands: int, values: dict[int, float], resolution: float = 1 / 6) -> None:
    transform = from_origin(-180, 90, resolution, resolution)
    with rasterio.open(path, 'w', driver='GTiff', width=2160, height=1080, count=bands, dtype='float32', crs='EPSG:4326', transform=transform, nodata=-9999, compress='deflate', SPARSE_OK='TRUE') as dataset:
        row, column = dataset.index(1.0, 1.0)
        for band, value in values.items():
            dataset.write(np.array([[value]], dtype='float32'), band, window=Window(column, row, 1, 1))


@pytest.fixture
def climate_client(tmp_path, monkeypatch):
    root = tmp_path / 'local'
    municipality = root / MUNICIPALITIES
    municipality.parent.mkdir(parents=True)
    with shapefile.Writer(str(municipality)) as writer:
        writer.field('CD_MUN', 'C', 7)
        writer.field('NM_MUN', 'C', 40)
        writer.field('SIGLA_UF', 'C', 2)
        writer.field('AREA_KM2', 'N', 15, 3)
        writer.poly([[(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]])
        writer.record('3550308', 'São Paulo', 'SP', 100.0)
    municipality.with_suffix('.prj').write_text(CRS.from_epsg(4674).to_wkt(), encoding='utf-8')
    climate_root = tmp_path / 'climate'
    climate_root.mkdir()
    raster(climate_root / climate.BASE_TEMPERATURE, 1, {1: 20})
    raster(climate_root / climate.BASE_PRECIPITATION, 1, {1: 1200})
    raster(climate_root / climate.FUTURE, 19, {1: 22, 12: 1300})
    raster(climate_root / climate.FUTURE_2070, 19, {1: 24, 12: 1400})
    for model_index, model in enumerate(climate.MODELS):
        for scenario in climate.SCENARIOS:
            for period in climate.PERIODS:
                filename = f'wc2.1_10m_bioc_{model}_{scenario}_{period}.tif'
                if not (climate_root / filename).exists():
                    raster(climate_root / filename, 19, {1: 22 + model_index + (scenario == 'ssp126') + (period == '2021-2040'), 12: 1300 + model_index * 100 + (scenario == 'ssp126') * 1000 + (period == '2021-2040') * 10})
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in climate_root.iterdir()}
    monkeypatch.setattr(climate, 'EXPECTED_HASHES', hashes)
    app = create_app(Settings(_env_file=None, database_url=None, local_data_dir=root, climate_data_dir=climate_root))
    with TestClient(app) as client:
        yield client, climate_root, hashes


def test_projection_uses_identified_bands_and_periods(climate_client):
    client, _, _ = climate_client
    response = client.get('/api/v1/climate/municipalities/3550308/projection')
    assert response.status_code == 200
    body = response.json()
    assert body['temperature'] == {'baseline_c': 20, 'projected_c': 22, 'change_c': 2}
    assert body['precipitation'] == {'baseline_mm_year': 1200, 'projected_mm_year': 1300, 'change_mm_year': 100}
    assert body['source']['model'] == 'ACCESS-CM2'
    assert body['source']['historical_period'] == '1970–2000'
    assert body['source']['scenario'] == 'SSP2-4.5'
    assert [member['model'] for member in body['members']] == list(climate.MODELS)
    assert body['uncertainty']['temperature_change_c'] == {'minimum': 2, 'maximum': 4, 'agreement': 'increase'}
    assert body['uncertainty']['precipitation_change_mm_year']['minimum'] == 100
    assert len(body['source']['files']) == 5
    assert all(len(item['sha256']) == 64 for item in body['source']['files'])


def test_selecting_future_period_uses_its_own_raster(climate_client):
    client, climate_root, _ = climate_client
    response = client.get('/api/v1/climate/municipalities/3550308/projection?period=2061-2080')
    assert response.status_code == 200
    assert response.json()['source']['future_period'] == '2061–2080'
    assert response.json()['temperature']['projected_c'] == 24
    assert response.json()['precipitation']['projected_mm_year'] == 1400
    assert client.get('/api/v1/climate/municipalities/3550308/projection?period=2076').status_code == 422
    assert client.get('/api/v1/climate/municipalities/3550308/projection?scenario=ssp585').status_code == 422
    alternative = client.get('/api/v1/climate/municipalities/3550308/projection?period=2021-2040&scenario=ssp126')
    assert alternative.status_code == 200
    assert alternative.json()['source']['scenario'] == 'SSP1-2.6'
    assert alternative.json()['temperature']['projected_c'] == 24
    assert alternative.json()['precipitation']['projected_mm_year'] == 2310
    assert alternative.json()['uncertainty']['temperature_change_c'] == {'minimum': 4, 'maximum': 6, 'agreement': 'increase'}
    (climate_root / climate.FUTURE_2070).unlink()
    assert client.get('/api/v1/climate/municipalities/3550308/projection?period=2061-2080').status_code == 409
    assert client.get('/api/v1/climate/municipalities/3550308/projection?period=2041-2060').status_code == 200


def test_invalid_hash_and_missing_file_are_rejected(climate_client):
    client, climate_root, hashes = climate_client
    hashes[climate.FUTURE] = 'wrong'
    assert client.get('/api/v1/climate/municipalities/3550308/projection').status_code == 409
    (climate_root / climate.FUTURE).unlink()
    assert client.get('/api/v1/climate/municipalities/3550308/projection').status_code == 409
    assert client.get('/api/v1/climate/municipalities/bad/projection').status_code == 422


def test_nodata_is_not_converted_to_zero(climate_client):
    client, climate_root, hashes = climate_client
    path = climate_root / climate.FUTURE
    raster(path, 19, {1: 22, 12: -9999})
    hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    response = client.get('/api/v1/climate/municipalities/3550308/projection')
    assert response.status_code == 409
    assert 'válidos' in response.json()['detail']


def test_incompatible_grid_is_rejected(climate_client):
    client, climate_root, hashes = climate_client
    path = climate_root / climate.FUTURE
    raster(path, 19, {1: 22, 12: 1300}, resolution=0.2)
    hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    response = client.get('/api/v1/climate/municipalities/3550308/projection')
    assert response.status_code == 409
    assert 'grade' in response.json()['detail']
