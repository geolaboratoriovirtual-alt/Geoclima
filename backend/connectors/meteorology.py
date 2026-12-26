import math
import re
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from backend.connectors.base import BaseConnector, CollectionResult, utcnow
from backend.errors import InvalidExternalData, SourceNotConfigured

DAILY_VARIABLES = (
    'temperature_2m_max', 'temperature_2m_min', 'temperature_2m_mean',
    'precipitation_sum', 'wind_speed_10m_max', 'shortwave_radiation_sum',
)
POWER_VARIABLES = {
    'T2M': 'temperature_2m_mean', 'T2M_MAX': 'temperature_2m_max',
    'T2M_MIN': 'temperature_2m_min', 'PRECTOTCORR': 'precipitation_sum',
    'RH2M': 'relative_humidity_2m_mean', 'WS10M': 'wind_speed_10m_mean',
    'PS': 'surface_pressure_mean', 'ALLSKY_SFC_SW_DWN': 'shortwave_radiation_mean',
}
INMET_VARIABLES = {
    'temp_max': 'temperature_2m_max', 'temp_min': 'temperature_2m_min',
    'umidade_max': 'relative_humidity_2m_max', 'umidade_min': 'relative_humidity_2m_min',
}
INMET_UNITS = {'temp_max': '°C', 'temp_min': '°C', 'umidade_max': '%', 'umidade_min': '%'}


def _number(value: Any, *, fill: float | None = None) -> float | None:
    if value is None or isinstance(value, bool) or value == '':
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise InvalidExternalData('A fonte enviou um valor meteorológico não numérico.') from exc
    if not math.isfinite(number):
        return None
    if fill is not None and math.isclose(number, fill, rel_tol=0, abs_tol=1e-9):
        return None
    return number


def _json(response: Any, source: str) -> Any:
    if len(response.content) > 12_000_000:
        raise InvalidExternalData(f'A resposta do {source} excedeu o limite de 12 MB.')
    try:
        return response.json()
    except ValueError as exc:
        raise InvalidExternalData(f'{source} respondeu, mas não enviou JSON válido.') from exc


def _url(base: str, parameters: dict[str, Any]) -> str:
    return f'{base}?{urlencode(parameters)}'


def _request_fields(request: dict[str, Any] | None) -> tuple[str, float, float]:
    if not request:
        raise SourceNotConfigured('Informe o município para consultar este produto meteorológico.')
    ibge_id = str(request.get('ibge_id', ''))
    if not re.fullmatch(r'[0-9]{7}', ibge_id):
        raise SourceNotConfigured('O código IBGE municipal é obrigatório e deve ter sete dígitos.')
    longitude = _number(request.get('longitude'))
    latitude = _number(request.get('latitude'))
    if longitude is None or latitude is None or not -180 <= longitude <= 180 or not -90 <= latitude <= 90:
        raise SourceNotConfigured('Coordenadas municipais válidas são obrigatórias.')
    return ibge_id, longitude, latitude


def _dates(request: dict[str, Any], *, archive: bool) -> tuple[date, date]:
    today = datetime.now().astimezone().date()
    default_end = today - timedelta(days=5 if archive else 0)
    try:
        end = date.fromisoformat(str(request.get('end') or default_end))
        start = date.fromisoformat(str(request.get('start') or end - timedelta(days=29)))
    except ValueError as exc:
        raise SourceNotConfigured('Use datas ISO válidas (AAAA-MM-DD).') from exc
    if start > end or (end - start).days > 366:
        raise SourceNotConfigured('O período deve ser crescente e limitado a 367 dias por consulta.')
    if archive and end > today - timedelta(days=2):
        raise SourceNotConfigured('O histórico pode ter defasagem de publicação; escolha uma data final anterior.')
    return start, end


def _base_payload(source: str, product: str, data_kind: str, request: dict[str, Any]) -> dict[str, Any]:
    return {
        'source': source, 'product': product, 'data_kind': data_kind,
        'ibge_id': request['ibge_id'], 'collected_at': utcnow().isoformat(),
        'requested_point': {'longitude': request['longitude'], 'latitude': request['latitude']},
        'point_method': 'Ponto interior da malha municipal IBGE 2025; não representa necessariamente a sede.',
        'series': [], 'observations': [], 'missing': {},
    }


def _daily_records(payload: dict[str, Any], row: dict[str, Any], day: str, units: dict[str, str], product: str) -> None:
    for variable, value in row.items():
        if variable == 'date' or variable not in units:
            continue
        observation = {
            'valid_at': day, 'time_basis': f"Data diária: {payload.get('timezone') or 'fuso não informado'}",
            'variable': variable, 'value': value, 'unit': units.get(variable),
            'quality_flag': 'source_missing' if value is None else 'as_published',
            'product': product,
        }
        payload['observations'].append(observation)
        if value is None:
            payload['missing'][variable] = payload['missing'].get(variable, 0) + 1


class OpenMeteoConnector(BaseConnector):
    def __init__(self, *args: Any, forecast_url: str, archive_url: str, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.forecast_url = forecast_url
        self.archive_url = archive_url

    async def collect(self, request: dict[str, Any] | None = None) -> CollectionResult:
        started = utcnow()
        ibge_id, longitude, latitude = _request_fields(request)
        assert request is not None
        product = str(request.get('product', 'forecast'))
        if product not in {'forecast', 'archive'}:
            raise SourceNotConfigured('Produto Open-Meteo deve ser forecast ou archive.')
        parameters: dict[str, Any] = {
            'latitude': latitude, 'longitude': longitude, 'daily': ','.join(DAILY_VARIABLES),
            'timezone': 'auto', 'wind_speed_unit': 'ms',
        }
        if product == 'forecast':
            parameters['forecast_days'] = 7
            endpoint = self.forecast_url
            data_kind = 'forecast'
        else:
            start, end = _dates(request, archive=True)
            parameters.update(start_date=start.isoformat(), end_date=end.isoformat())
            endpoint = self.archive_url
            data_kind = 'reanalysis'
        response = await self._request(_url(endpoint, parameters), headers={'Accept': 'application/json'})
        raw = _json(response, 'Open-Meteo')
        if not isinstance(raw, dict) or raw.get('error') or not isinstance(raw.get('daily'), dict):
            raise InvalidExternalData('Open-Meteo não enviou o bloco diário esperado.')
        daily = raw['daily']
        days = daily.get('time')
        if not isinstance(days, list) or not days or len(days) > 367 or len(set(map(str, days))) != len(days):
            raise InvalidExternalData('Open-Meteo não enviou um período diário válido.')
        for variable in DAILY_VARIABLES:
            values = daily.get(variable)
            if not isinstance(values, list) or len(values) != len(days):
                raise InvalidExternalData(f'Open-Meteo enviou a variável {variable} com comprimento incompatível.')
        payload = _base_payload('open_meteo', product, data_kind, {**request, 'ibge_id': ibge_id})
        payload.update({
            'documentation': 'https://open-meteo.com/en/docs',
            'attribution': 'Open-Meteo; os dados meteorológicos seguem as licenças e atribuições dos modelos indicados pelo provedor.',
            'timezone': raw.get('timezone'), 'utc_offset_seconds': raw.get('utc_offset_seconds'),
            'returned_point': {'longitude': raw.get('longitude'), 'latitude': raw.get('latitude')},
            'elevation_m': _number(raw.get('elevation')),
            'model': 'Seleção automática do provedor; o modelo individual não foi informado nesta resposta.',
            'spatial_support': 'Ponto/célula de grade próxima às coordenadas; não é média do território municipal.',
            'units': {variable: raw.get('daily_units', {}).get(variable) for variable in DAILY_VARIABLES},
        })
        for index, raw_day in enumerate(days):
            try:
                day = date.fromisoformat(str(raw_day)).isoformat()
            except ValueError as exc:
                raise InvalidExternalData('Open-Meteo enviou uma data diária inválida.') from exc
            row = {'date': day}
            for variable in DAILY_VARIABLES:
                row[variable] = _number(daily[variable][index])
            payload['series'].append(row)
            _daily_records(payload, row, day, payload['units'], product)
        finished = utcnow()
        self._success(finished)
        missing = bool(payload['missing'])
        return CollectionResult(
            source='open_meteo', status='partial' if missing else 'success', started_at=started, finished_at=finished,
            records_received=len(payload['series']),
            message='Resposta diária oficial do Open-Meteo interpretada; valores ausentes permanecem nulos.',
            details={'product': product, 'ibge_id': ibge_id, 'days': len(days), 'missing': payload['missing']}, payload=payload,
        )


class NasaPowerConnector(BaseConnector):
    def __init__(self, *args: Any, endpoint: str, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.endpoint = endpoint

    async def collect(self, request: dict[str, Any] | None = None) -> CollectionResult:
        started = utcnow()
        ibge_id, longitude, latitude = _request_fields(request)
        assert request is not None
        start, end = _dates(request, archive=True)
        parameters = {
            'parameters': ','.join(POWER_VARIABLES), 'community': 'SB',
            'longitude': longitude, 'latitude': latitude,
            'start': start.strftime('%Y%m%d'), 'end': end.strftime('%Y%m%d'),
            'format': 'JSON', 'time-standard': 'UTC',
        }
        response = await self._request(_url(self.endpoint, parameters), headers={'Accept': 'application/json'})
        raw = _json(response, 'NASA POWER')
        if not isinstance(raw, dict) or raw.get('type') != 'Feature':
            raise InvalidExternalData('NASA POWER não enviou a estrutura Feature esperada.')
        properties = raw.get('properties', {})
        parameter_data = properties.get('parameter', {})
        if not isinstance(parameter_data, dict):
            raise InvalidExternalData('NASA POWER não enviou parâmetros diários.')
        reported_days = {str(day) for values in parameter_data.values() if isinstance(values, dict) for day in values}
        if not reported_days or len(reported_days) > 367:
            raise InvalidExternalData('NASA POWER não enviou dias válidos para o período solicitado.')
        try:
            if any(not start <= datetime.strptime(day, '%Y%m%d').date() <= end for day in reported_days):
                raise InvalidExternalData('NASA POWER enviou dias fora do período solicitado.')
        except ValueError as exc:
            raise InvalidExternalData('NASA POWER enviou uma data diária inválida.') from exc
        days = [(start + timedelta(days=index)).strftime('%Y%m%d') for index in range((end - start).days + 1)]
        fill_value = raw.get('header', {}).get('fill_value', -999)
        fill = _number(fill_value)
        parameter_info = raw.get('parameters', {})
        payload = _base_payload('nasa_power', 'daily_point', 'satellite_reanalysis', {**request, 'ibge_id': ibge_id})
        payload.update({
            'documentation': 'https://power.larc.nasa.gov/docs/services/api/temporal/daily/',
            'attribution': 'NASA Langley Research Center POWER Project.',
            'timezone': 'UTC', 'model': raw.get('header', {}).get('title'),
            'returned_point': {'coordinates': raw.get('geometry', {}).get('coordinates')},
            'spatial_support': 'Célula de grade NASA POWER no ponto consultado; não é observação de estação nem média municipal.',
            'parameter_metadata': parameter_info,
            'units': {},
        })
        for source_variable, variable in POWER_VARIABLES.items():
            metadata = parameter_info.get(source_variable, {}) if isinstance(parameter_info, dict) else {}
            payload['units'][variable] = metadata.get('units') if isinstance(metadata, dict) else None
        for raw_day in days:
            try:
                day = datetime.strptime(raw_day, '%Y%m%d').date().isoformat()
            except ValueError as exc:
                raise InvalidExternalData('NASA POWER enviou uma data diária inválida.') from exc
            row = {'date': day}
            for source_variable, variable in POWER_VARIABLES.items():
                values = parameter_data.get(source_variable, {})
                row[variable] = _number(values.get(raw_day), fill=fill) if isinstance(values, dict) else None
            payload['series'].append(row)
            _daily_records(payload, row, day, payload['units'], 'daily_point')
        payload['period'] = {'start': start.isoformat(), 'end': end.isoformat()}
        finished = utcnow()
        self._success(finished)
        return CollectionResult(
            source='nasa_power', status='partial' if payload['missing'] else 'success', started_at=started, finished_at=finished,
            records_received=len(payload['series']),
            message='Série diária NASA POWER interpretada com metadados; o valor de preenchimento da fonte foi mantido como ausente.',
            details={'product': 'daily_point', 'ibge_id': ibge_id, 'start': start.isoformat(), 'end': end.isoformat(), 'days': len(days), 'missing': payload['missing']},
            payload=payload,
        )


class InmetConnector(BaseConnector):
    stations_url = 'https://apitempo.inmet.gov.br/estacoes'
    forecast_url = 'https://apiprevmet3.inmet.gov.br/previsao'

    async def collect(self, request: dict[str, Any] | None = None) -> CollectionResult:
        if not request:
            raise SourceNotConfigured('Selecione o catálogo de estações ou uma previsão municipal INMET.')
        if request.get('product') == 'stations':
            return await self._stations()
        if request.get('product') == 'forecast':
            return await self._forecast(request)
        raise SourceNotConfigured('Produto INMET deve ser stations ou forecast.')

    async def _forecast(self, request: dict[str, Any]) -> CollectionResult:
        started = utcnow()
        ibge_id = str(request.get('ibge_id', ''))
        if not re.fullmatch(r'[0-9]{7}', ibge_id):
            raise SourceNotConfigured('O código IBGE municipal é obrigatório para a previsão INMET.')
        response = await self._request(f'{self.forecast_url}/{ibge_id}', headers={'Accept': 'application/json'})
        raw = _json(response, 'INMET')
        if not isinstance(raw, dict) or not isinstance(raw.get(ibge_id), dict):
            raise InvalidExternalData('INMET não enviou a previsão do município solicitado.')
        payload = _base_payload('inmet', 'municipal_forecast', 'forecast', {
            'ibge_id': ibge_id, 'longitude': request.get('longitude'), 'latitude': request.get('latitude'),
        })
        payload.update({
            'documentation': 'https://portal.inmet.gov.br/manual/',
            'attribution': 'Instituto Nacional de Meteorologia — INMET.',
            'model': 'Previsão municipal INMET; modelo numérico não identificado nesta resposta.',
            'point_method': 'Consulta por código IBGE; nenhuma coordenada foi usada.',
            'requested_point': None,
            'spatial_support': 'Previsão municipal oficial; não representa uma estação específica.',
            'timezone': 'Data local publicada pelo INMET',
            'units': {variable: INMET_UNITS[field] for field, variable in INMET_VARIABLES.items()},
        })
        for raw_day, periods in raw[ibge_id].items():
            try:
                day = datetime.strptime(raw_day, '%d/%m/%Y').date().isoformat()
            except (ValueError, TypeError) as exc:
                raise InvalidExternalData('INMET enviou uma data de previsão inválida.') from exc
            if not isinstance(periods, dict):
                raise InvalidExternalData('INMET enviou períodos de previsão inválidos.')
            candidates = [periods] if 'temp_max' in periods else [periods.get(key, {}) for key in ('tarde', 'manha', 'noite')]
            selected = next((part for part in candidates if isinstance(part, dict) and any(field in part for field in INMET_VARIABLES)), {})
            selected_period = next((key for key, value in periods.items() if value is selected), 'dia')
            row = {
                'date': day, 'period': selected_period, 'summary': selected.get('resumo') or None,
                'wind_direction': selected.get('dir_vento') or None,
                'wind_intensity': selected.get('int_vento') or None,
            }
            for field, variable in INMET_VARIABLES.items():
                row[variable] = _number(selected.get(field))
            payload['series'].append(row)
            _daily_records(payload, row, day, payload['units'], 'municipal_forecast')
            for item in payload['observations'][-len(INMET_VARIABLES):]:
                item['time_basis'] += f'; período INMET: {selected_period}'
        if not payload['series']:
            raise InvalidExternalData('INMET não enviou dias de previsão para o município.')
        finished = utcnow()
        self._success(finished)
        return CollectionResult(
            source='inmet', status='partial' if payload['missing'] else 'success', started_at=started, finished_at=finished,
            records_received=len(payload['series']),
            message='Previsão municipal INMET interpretada; períodos vazios e campos ausentes não foram preenchidos.',
            details={'product': 'municipal_forecast', 'ibge_id': ibge_id, 'days': len(payload['series']), 'missing': payload['missing']}, payload=payload,
        )

    async def _stations(self) -> CollectionResult:
        started = utcnow()
        stations: list[dict[str, Any]] = []
        skipped = 0
        for station_type in ('T', 'M'):
            response = await self._request(f'{self.stations_url}/{station_type}', headers={'Accept': 'application/json'})
            raw = _json(response, 'INMET')
            if not isinstance(raw, list):
                raise InvalidExternalData('INMET não enviou uma lista de estações.')
            for item in raw:
                if not isinstance(item, dict):
                    skipped += 1
                    continue
                try:
                    code = str(item.get('CD_ESTACAO') or '').strip()
                    name = str(item.get('DC_NOME') or '').strip()
                    longitude = _number(item.get('VL_LONGITUDE'))
                    latitude = _number(item.get('VL_LATITUDE'))
                    if not code or not name or longitude is None or latitude is None or not -180 <= longitude <= 180 or not -90 <= latitude <= 90:
                        raise ValueError('Estação sem identificação ou coordenadas válidas.')
                    stations.append({
                        'code': f'{station_type}:{code}', 'external_code': code, 'name': name,
                        'station_type': 'automática' if station_type == 'T' else 'manual',
                        'state': item.get('SG_ESTADO'), 'status': item.get('CD_SITUACAO'),
                        'operator': item.get('SG_ENTIDADE'),
                        'longitude': longitude, 'latitude': latitude,
                        'elevation_m': _number(item.get('VL_ALTITUDE')),
                        'municipality_ibge_id': str(item.get('CD_MUNICIPIO')) if re.fullmatch(r'[0-9]{7}', str(item.get('CD_MUNICIPIO', ''))) else None,
                    })
                except (KeyError, ValueError, TypeError, InvalidExternalData):
                    skipped += 1
        if not stations:
            raise InvalidExternalData('INMET não enviou estações com identificação e coordenadas válidas.')
        finished = utcnow()
        self._success(finished)
        return CollectionResult(
            source='inmet', status='partial' if skipped else 'success', started_at=started, finished_at=finished,
            records_received=len(stations),
            message='Catálogo oficial de estações automáticas e manuais obtido; nenhuma série horária foi inferida.',
            details={'product': 'stations', 'stations': len(stations), 'skipped': skipped},
            payload={'stations': stations, 'observations': [], 'collected_at': finished.isoformat()},
        )
