import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.errors import DataUnavailable
from backend.main import create_app
from backend.processing import climate_projection as climate


@pytest.fixture
def point_catalog(tmp_path, monkeypatch):
    path = tmp_path / 'points.json'
    path.write_text(json.dumps({'points': {'3136207': [-43.1, -19.8]}}), encoding='utf-8')
    monkeypatch.setattr(climate, 'POINT_CATALOG', path)
    climate._point_catalog.cache_clear()
    yield path
    climate._point_catalog.cache_clear()


def test_location_uses_packaged_points_without_local_mesh(tmp_path, point_catalog):
    app = create_app(Settings(_env_file=None, local_data_dir=tmp_path / 'missing', climate_data_dir=tmp_path / 'missing_climate', database_url=None))
    with TestClient(app) as client:
        response = client.get('/api/v1/climate/municipalities/3136207/location')
        assert response.status_code == 200
        assert response.json()['longitude'] == -43.1
        assert response.json()['latitude'] == -19.8
        assert 'IBGE 2025' in response.json()['method']
        assert client.get('/api/v1/climate/municipalities/9999999/location').status_code == 409
        summary = client.get('/api/v1/local-data/municipalities/3136207').json()
        mesh = next(item for item in summary['quality_checks'] if item['dataset'] == 'Malha municipal')
        assert mesh['status'] == 'não disponível'
        projection = client.get('/api/v1/climate/municipalities/3136207/projection')
        assert projection.status_code == 409
        assert 'não instalado' in projection.json()['detail']


def test_unavailable_or_invalid_point_is_rejected(tmp_path, point_catalog):
    point_catalog.write_text(json.dumps({'points': {'3136207': [None, -19.8]}}), encoding='utf-8')
    with pytest.raises(DataUnavailable):
        climate._municipal_point(tmp_path, '3136207')
    climate._point_catalog.cache_clear()
    point_catalog.unlink()
    with pytest.raises(DataUnavailable):
        climate._municipal_point(tmp_path, '3136207')


def test_shipped_catalog_covers_pilot_and_excludes_nonmunicipal_areas():
    catalog = json.loads(Path(climate.POINT_CATALOG).read_text(encoding='utf-8'))
    assert len(catalog['points']) == 5571
    assert catalog['skipped_invalid'] == []
    assert set(catalog['excluded_nonmunicipal']) == {'4300001', '4300002'}
    longitude, latitude = catalog['points']['3136207']
    assert -44 < longitude < -43
    assert -21 < latitude < -19
    assert len(catalog['source_sha256']) == 4
