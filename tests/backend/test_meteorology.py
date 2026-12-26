import asyncio

import httpx
import pytest

from backend.catalog import source_catalog
from backend.connectors.meteorology import DAILY_VARIABLES, InmetConnector, NasaPowerConnector, OpenMeteoConnector
from backend.errors import InvalidExternalData


REQUEST = {'ibge_id': '3136207', 'longitude': -43.17, 'latitude': -19.81}


def test_open_meteo_validates_and_preserves_missing_and_zero(settings):
    def handler(request):
        assert request.url.params['wind_speed_unit'] == 'ms'
        assert set(request.url.params['daily'].split(',')) == set(DAILY_VARIABLES)
        values = {variable: [0, None] for variable in DAILY_VARIABLES}
        return httpx.Response(200, json={
            'latitude': -19.8, 'longitude': -43.2, 'timezone': 'America/Sao_Paulo',
            'daily_units': {variable: 'mm' for variable in DAILY_VARIABLES},
            'daily': {'time': ['2025-01-01', '2025-01-02'], **values},
        })

    async def scenario():
        connector = OpenMeteoConnector(source_catalog(settings)['open_meteo'], forecast_url=settings.openmeteo_base_url,
                                       archive_url=settings.openmeteo_archive_url, transport=httpx.MockTransport(handler), retries=0)
        result = await connector.collect({**REQUEST, 'product': 'forecast'})
        assert result.status == 'partial'
        assert result.payload['series'][0]['precipitation_sum'] == 0
        assert result.payload['series'][1]['precipitation_sum'] is None
        assert result.payload['observations'][0]['valid_at'] == '2025-01-01'
        assert 'America/Sao_Paulo' in result.payload['observations'][0]['time_basis']
        assert result.records_persisted == 0

    asyncio.run(scenario())


def test_open_meteo_rejects_malformed_daily_series(settings):
    async def scenario():
        connector = OpenMeteoConnector(source_catalog(settings)['open_meteo'], forecast_url=settings.openmeteo_base_url,
                                       archive_url=settings.openmeteo_archive_url, retries=0,
                                       transport=httpx.MockTransport(lambda request: httpx.Response(200, json={'daily': {'time': ['2025-01-01']}})))
        with pytest.raises(InvalidExternalData):
            await connector.collect({**REQUEST, 'product': 'forecast'})

    asyncio.run(scenario())


def test_nasa_power_fill_missing_days_and_original_unit(settings):
    def handler(request):
        assert request.url.params['time-standard'] == 'UTC'
        return httpx.Response(200, json={
            'type': 'Feature', 'geometry': {'coordinates': [-43.17, -19.81]},
            'header': {'fill_value': -999.0, 'title': 'POWER daily'},
            'parameters': {'PS': {'units': 'kPa'}},
            'properties': {'parameter': {'PS': {'20250101': 90.0, '20250103': -999.0}}},
        })

    async def scenario():
        connector = NasaPowerConnector(source_catalog(settings)['nasa_power'], endpoint=settings.nasa_power_base_url,
                                       transport=httpx.MockTransport(handler), retries=0)
        result = await connector.collect({**REQUEST, 'start': '2025-01-01', 'end': '2025-01-03'})
        assert result.status == 'partial'
        assert len(result.payload['series']) == 3
        assert [row['surface_pressure_mean'] for row in result.payload['series']] == [90.0, None, None]
        assert result.payload['units']['surface_pressure_mean'] == 'kPa'
        assert result.payload['timezone'] == 'UTC'

    asyncio.run(scenario())


def test_inmet_parses_forecast_period_and_never_infers_empty_values(settings):
    payload = {'3136207': {'01/01/2025': {'manha': {'temp_max': 30, 'temp_min': 19, 'umidade_max': 80, 'umidade_min': 40}}, '02/01/2025': {}}}
    async def scenario():
        connector = InmetConnector(source_catalog(settings)['inmet'], retries=0,
                                   transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)))
        result = await connector.collect({**REQUEST, 'product': 'forecast'})
        assert result.status == 'partial'
        assert result.payload['series'][0]['period'] == 'manha'
        assert result.payload['series'][0]['temperature_2m_max'] == 30
        assert result.payload['series'][1]['temperature_2m_max'] is None
        assert len(result.payload['observations']) == 8
        assert 'manha' in result.payload['observations'][0]['time_basis']

    asyncio.run(scenario())


def test_inmet_station_catalog_keeps_station_operator_and_skips_invalid(settings):
    def handler(request):
        if request.url.path.endswith('/T'):
            return httpx.Response(200, json=[
                {'CD_ESTACAO': 'A123', 'DC_NOME': 'TESTE', 'VL_LONGITUDE': '-43.1', 'VL_LATITUDE': '-19.8', 'SG_ENTIDADE': 'OTHER', 'CD_SITUACAO': 'Operante'},
                {'CD_ESTACAO': 'A124', 'DC_NOME': 'SEM COORDENADAS'},
            ])
        return httpx.Response(200, json=[])

    async def scenario():
        connector = InmetConnector(source_catalog(settings)['inmet'], retries=0, transport=httpx.MockTransport(handler))
        result = await connector.collect({'product': 'stations'})
        assert result.status == 'partial'
        assert result.records_received == 1
        assert result.details['skipped'] == 1
        assert result.payload['stations'][0]['operator'] == 'OTHER'
        assert result.payload['stations'][0]['municipality_ibge_id'] is None

    asyncio.run(scenario())


def test_admin_weather_route_requires_auth_and_rejects_wrong_product(client):
    path = '/api/v1/admin/collections/inmet/municipalities/3500101'
    assert client.post(path).status_code == 401
    response = client.post(path, params={'product': 'archive'}, headers={'Authorization': 'Bearer test-secret'})
    assert response.status_code == 409
    assert client.get('/api/v1/climate/municipalities/3500101/weather-records').status_code == 503


def test_admin_weather_route_returns_parsed_data_without_claiming_persistence(client, app):
    payload = {'3500101': {'01/01/2025': {'manha': {'temp_max': 30, 'temp_min': 20}}}}
    app.state.collections.connectors['inmet'].transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    response = client.post('/api/v1/admin/collections/inmet/municipalities/3500101', headers={'Authorization': 'Bearer test-secret'})
    assert response.status_code == 200
    assert response.json()['records_persisted'] == 0
    assert response.json()['data']['series'][0]['temperature_2m_max'] == 30
    assert 'Banco não configurado' in response.json()['message']
