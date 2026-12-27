import copy

import pytest

from backend.processing import nasa_projection as nasa


@pytest.fixture
def catalog():
    members = [
        {'model': model, 'historical_temperature_c': 20, 'projected_temperature_c': 22,
         'historical_precipitation_mm_year': 1000, 'projected_precipitation_mm_year': 1100,
         'cell_latitude': -19.875, 'cell_longitude': -43.875}
        for model in sorted(nasa.EXPECTED_MODELS)
    ]
    municipality = {'point_latitude': -19.92, 'point_longitude': -43.95, 'members': members}
    return {
        'source': 'NASA NEX-GDDP-CMIP6 v2.0', 'scenario': 'SSP2-4.5',
        'future_period': '2041-2060', 'generated_at': '2026-12-27T00:00:00Z',
        'methodology_version': 'nasa-nex-national-1',
        'municipalities': {'3106200': municipality, '3136207': copy.deepcopy(municipality)},
        'unavailable': ['1720937'],
    }


def test_national_coverage_uses_available_catalog_without_database(client, monkeypatch, catalog):
    monkeypatch.setattr(nasa, '_catalog', lambda: catalog)
    response = client.get('/api/v1/climate/nasa-projection/coverage')
    assert response.status_code == 200
    assert response.json() == {
        'available': 2, 'unavailable': 1, 'total': 3, 'scope': 'national',
        'source': 'NASA NEX-GDDP-CMIP6 v2.0', 'scenario': 'SSP2-4.5',
        'future_period': '2041-2060', 'generated_at': '2026-12-27T00:00:00Z',
    }


def test_incomplete_or_nonfinite_municipal_data_is_not_counted_as_available(client, monkeypatch, catalog):
    catalog['municipalities']['3136207']['members'][0]['projected_temperature_c'] = float('nan')
    monkeypatch.setattr(nasa, '_catalog', lambda: catalog)
    response = client.get('/api/v1/climate/nasa-projection/coverage')
    assert response.status_code == 200
    assert (response.json()['available'], response.json()['unavailable'], response.json()['total']) == (1, 2, 3)


def test_pilot_does_not_claim_national_total(client, monkeypatch, catalog):
    catalog['methodology_version'] = 'nasa-nex-pilot-1'
    catalog.pop('unavailable')
    monkeypatch.setattr(nasa, '_catalog', lambda: catalog)
    result = client.get('/api/v1/climate/nasa-projection/coverage').json()
    assert result['scope'] == 'pilot'
    assert result['available'] == 2
    assert result['unavailable'] is None
    assert result['total'] is None


@pytest.mark.parametrize('missing', [None, ['1720937', '1720937'], ['3106200'], ['invalid']])
def test_invalid_national_coverage_is_not_reported(client, monkeypatch, catalog, missing):
    catalog['unavailable'] = missing
    monkeypatch.setattr(nasa, '_catalog', lambda: catalog)
    assert client.get('/api/v1/climate/nasa-projection/coverage').status_code == 409


def test_installed_national_catalog_coverage(client):
    response = client.get('/api/v1/climate/nasa-projection/coverage')
    assert response.status_code == 200
    result = response.json()
    assert result['scope'] == 'national'
    assert result['available'] == 5560
    assert result['unavailable'] == 11
    assert result['total'] == 5571
