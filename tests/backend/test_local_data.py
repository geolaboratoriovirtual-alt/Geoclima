from pathlib import Path

import openpyxl
import pytest
import shapefile
from fastapi.testclient import TestClient
from pyproj import CRS
from shapely.geometry import shape

from backend.config import Settings
from backend.main import create_app
from backend.processing import local_data


def write_shapes(root: Path) -> None:
    municipality = root / local_data.MUNICIPALITIES
    municipality.parent.mkdir(parents=True)
    with shapefile.Writer(str(municipality)) as writer:
        writer.field('CD_MUN', 'C', 7)
        writer.field('NM_MUN', 'C', 40)
        writer.field('SIGLA_UF', 'C', 2)
        writer.field('AREA_KM2', 'N', 15, 3)
        writer.poly([[(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]])
        writer.record('3550308', 'São Paulo', 'SP', 100.0)
    municipality.with_suffix('.prj').write_text(CRS.from_epsg(4674).to_wkt(), encoding='utf-8')
    vegetation = root / local_data.VEGETATION
    vegetation.parent.mkdir(parents=True)
    with shapefile.Writer(str(vegetation)) as writer:
        writer.field('legenda', 'C', 80)
        writer.field('leg_sup', 'C', 80)
        writer.poly([[(-1, -1), (-1, 1), (1, 1), (1, -1), (-1, -1)]])
        writer.record('Vegetação natural', 'Vegetação Natural Dominante')
        writer.poly([[(4, 4), (4, 5), (5, 5), (5, 4), (4, 4)]])
        writer.record('Outra classe', 'Área Antrópica Dominante')
    vegetation.with_suffix('.prj').write_text(CRS.from_epsg(4674).to_wkt(), encoding='utf-8')


def write_soils(root: Path) -> None:
    soil = root / local_data.SOILS
    soil.parent.mkdir(parents=True)
    with shapefile.Writer(str(soil), encoding='latin1') as writer:
        writer.field('SIMBOLO', 'C', 25)
        writer.field('COMP11', 'C', 60)
        writer.field('TEXTURA', 'C', 50)
        writer.poly([[(0, 0), (0, 2), (1, 2), (1, 0), (0, 0)]])
        writer.record('LV20', 'Latossolos Vermelhos Distrofierricos', 'Média')
        writer.poly([[(1, 1), (1, 2), (2, 2), (2, 1), (1, 1)]])
        writer.record('PV4', 'Argissolos Vermelho-Amarelo Distroficos', '')
        writer.poly([[(1.4, 0), (1.5, 0), (1.5, 1), (1.4, 1), (1.4, 0)]])
        writer.record('AGUA', '', 'Indiscriminada')
        writer.poly([[(4, 4), (4, 5), (5, 5), (5, 4), (4, 4)]])
        writer.record('RL1', 'Plintossolos Pétricos Concrecionários', 'Arenosa')


def write_population(root: Path) -> None:
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = 'MUNICÍPIOS'
    sheet.append(['ESTIMATIVAS DA POPULAÇÃO RESIDENTE NOS MUNICÍPIOS COM DATA DE REFERÊNCIA EM 1º DE JULHO DE 2026'])
    sheet.append(['UF', 'COD. UF', 'COD. MUNIC', 'NOME DO MUNICÍPIO', 'POPULAÇÃO ESTIMADA', 'NOTA'])
    sheet.append(['SP', 35, '50308', 'São Paulo', 1200, '(1)'])
    sheet.append(['(1) Nota metodológica da fonte.'])
    book.save(root / local_data.POPULATION)


@pytest.fixture
def local_client(tmp_path: Path):
    write_shapes(tmp_path)
    write_soils(tmp_path)
    write_population(tmp_path)
    app = create_app(Settings(_env_file=None, database_url=None, scheduler_enabled=False, local_data_dir=tmp_path, cache_dir=tmp_path / 'cache'))
    with TestClient(app) as client:
        yield client


def test_local_population_area_and_note(local_client):
    response = local_client.get('/api/v1/local-data/municipalities/3550308')
    assert response.status_code == 200
    body = response.json()
    assert body['population']['value'] == 1200
    assert body['population']['note'] == '(1) Nota metodológica da fonte.'
    assert body['area']['value_km2'] == 100
    assert body['density']['value_per_km2'] == 12
    assert body['vegetation_available'] is True
    assert body['soil_available'] is True
    assert len(body['quality_checks']) == 5
    assert body['quality_checks'][3]['dataset'] == 'Inundação'
    assert body['quality_checks'][-1]['status'] == 'não realizada'


def test_soil_is_clipped_with_composition(local_client):
    response = local_client.get('/api/v1/local-data/municipalities/3550308/soil')
    assert response.status_code == 200
    assert response.headers['content-type'].startswith('application/geo+json')
    body = response.json()
    assert len(body['features']) == 3
    assert body['metadata']['crs_inferred'] is True
    assert body['metadata']['truncated'] is False
    assert body['metadata']['dominant_order'] == 'Latossolos'
    composition = body['metadata']['composition']
    assert [entry['order'] for entry in composition] == ['Latossolos', 'Argissolos', 'Água']
    assert [entry['share_percent'] for entry in composition] == [64.3, 32.5, 3.2]
    assert sum(entry['share_percent'] for entry in composition) == 100.0
    assert shape(body['features'][0]['geometry']).bounds == (0.0, 0.0, 1.0, 2.0)
    assert body['features'][0]['properties'] == {'class': 'Latossolos Vermelhos Distrofierricos', 'order': 'Latossolos', 'symbol': 'LV20', 'texture': 'Média'}
    assert body['features'][2]['properties']['class'] == 'Água'


def test_soil_unknown_municipality_and_projected_layer_are_rejected(tmp_path, local_client):
    assert local_client.get('/api/v1/local-data/municipalities/3106200/soil').status_code == 409
    soil_path = tmp_path / local_data.SOILS
    projected = tmp_path / 'projected_soil'
    with shapefile.Writer(str(projected)) as writer:
        writer.field('SIMBOLO', 'C', 25)
        writer.field('COMP11', 'C', 60)
        writer.field('TEXTURA', 'C', 50)
        writer.poly([[(100000, 200000), (100100, 200000), (100100, 200100), (100000, 200100), (100000, 200000)]])
        writer.record('LV1', 'Latossolos', '')
    for ext in ('.shp', '.shx', '.dbf'):
        soil_path.with_suffix(ext).unlink()
        projected.with_suffix(ext).replace(soil_path.with_suffix(ext))
    local_data._soil_cached.cache_clear()
    assert local_client.get('/api/v1/local-data/municipalities/3550308/soil').status_code == 409


def test_vegetation_is_clipped_and_other_features_are_excluded(local_client):
    response = local_client.get('/api/v1/local-data/municipalities/3550308/vegetation')
    assert response.status_code == 200
    body = response.json()
    assert len(body['features']) == 1
    assert body['metadata']['truncated'] is False
    assert shape(body['features'][0]['geometry']).bounds == (0.0, 0.0, 1.0, 1.0)
    assert body['features'][0]['properties']['class'] == 'Vegetação natural'
    assert body['features'][0]['properties']['group'] == 'Vegetação Natural Dominante'


def test_vegetation_limit_is_explicit(local_client, monkeypatch):
    local_data._vegetation_cached.cache_clear()
    monkeypatch.setattr(local_data, 'MAX_FEATURES', 0)
    response = local_client.get('/api/v1/local-data/municipalities/3550308/vegetation')
    assert response.status_code == 200
    assert response.json()['metadata']['truncated'] is True
    assert response.json()['features'] == []
    local_data._vegetation_cached.cache_clear()


def test_map_serves_local_municipality_mesh(local_client, tmp_path):
    from backend.processing import territory_map

    territory_map._territory_bytes.cache_clear()
    national = local_client.get('/api/v1/local-data/territories/geojson')
    assert national.status_code == 200
    assert national.headers['content-type'].startswith('application/geo+json')
    body = national.json()
    assert body['metadata']['source'].startswith('Malha Municipal Digital do IBGE 2025')
    assert body['metadata']['message'].startswith('Estados obtidos pela união dos municípios')
    assert [feature['properties'] for feature in body['features']] == [{'codarea': '35', 'nome': 'São Paulo', 'uf': 'SP'}]
    state = local_client.get('/api/v1/local-data/territories/geojson?state=SP')
    assert state.status_code == 200
    features = state.json()['features']
    assert [feature['properties']['codarea'] for feature in features] == ['3550308']
    assert features[0]['properties']['nome'] == 'São Paulo'
    assert features[0]['properties']['uf'] == 'SP'
    assert shape(features[0]['geometry']).bounds == (0.0, 0.0, 2.0, 2.0)
    assert (tmp_path / 'cache' / 'territory' / 'states.geojson').is_file()
    assert (tmp_path / 'cache' / 'territory' / 'municipalities_SP.geojson').is_file()
    territory_map._territory_bytes.cache_clear()
    assert local_client.get('/api/v1/local-data/territories/geojson').content == national.content
    territory_map._territory_bytes.cache_clear()


def test_map_without_municipalities_returns_empty_not_zero(tmp_path):
    write_shapes(tmp_path)
    app = create_app(Settings(_env_file=None, database_url=None, scheduler_enabled=False, local_data_dir=tmp_path, cache_dir=tmp_path / 'cache'))
    with TestClient(app) as client:
        response = client.get('/api/v1/local-data/territories/geojson?state=AC')
        assert response.status_code == 200
        assert response.json()['features'] == []
        assert response.json()['metadata']['feature_count'] == 0


def test_map_validates_uf_and_missing_files(tmp_path):
    app = create_app(Settings(_env_file=None, database_url=None, scheduler_enabled=False, local_data_dir=tmp_path, cache_dir=tmp_path / 'cache'))
    with TestClient(app) as client:
        assert client.get('/api/v1/local-data/territories/geojson').status_code == 409
        assert client.get('/api/v1/local-data/territories/geojson?state=XX').status_code == 409
        assert client.get('/api/v1/local-data/territories/geojson?state=sp').status_code == 422


def test_missing_data_and_bad_code(tmp_path):
    app = create_app(Settings(_env_file=None, database_url=None, scheduler_enabled=False, local_data_dir=tmp_path))
    with TestClient(app) as client:
        body = client.get('/api/v1/local-data/municipalities/3550308').json()
        assert body['population'] is None
        assert body['density'] is None
        assert body['vegetation_available'] is False
        assert body['soil_available'] is False
        assert client.get('/api/v1/local-data/municipalities/3550308/vegetation').status_code == 409
        assert client.get('/api/v1/local-data/municipalities/3550308/soil').status_code == 409
        assert client.get('/api/v1/local-data/municipalities/invalid').status_code == 422


def test_missing_crs_blocks_geometry(local_client, tmp_path):
    (tmp_path / local_data.VEGETATION).with_suffix('.prj').unlink()
    assert local_client.get('/api/v1/local-data/municipalities/3550308/vegetation').status_code == 409


def test_incompatible_population_period_is_not_mislabeled(tmp_path):
    write_population(tmp_path)
    path = tmp_path / local_data.POPULATION
    book = openpyxl.load_workbook(path)
    book['MUNICÍPIOS']['A1'] = 'Estimativas de 2020'
    book.save(path)
    result = local_data.local_summary(tmp_path, '3550308')
    assert result['population'] is None
    assert result['density'] is None
    assert result['warnings']
