import json
import math
from functools import lru_cache
from pathlib import Path
from statistics import fmean

from backend.errors import DataUnavailable, ResourceNotFound

CATALOG = Path(__file__).resolve().parent.parent / 'data' / 'nasa_projection_pilot.json'
NATIONAL_CATALOG = Path(__file__).resolve().parent.parent / 'data' / 'nasa_projection_national.json'
EXPECTED_MODELS = {'ACCESS-CM2', 'MIROC6', 'MPI-ESM1-2-HR'}


@lru_cache(maxsize=1)
def _catalog() -> dict:
    try:
        path = NATIONAL_CATALOG if NATIONAL_CATALOG.is_file() else CATALOG
        with path.open(encoding='utf-8') as file:
            data = json.load(file)
        if (not isinstance(data, dict) or data.get('methodology_version') not in {'nasa-nex-pilot-1', 'nasa-nex-national-1'}
            or data.get('reference_period') != '1995-2014' or data.get('future_period') != '2041-2060'
            or data.get('scenario') != 'SSP2-4.5' or not isinstance(data.get('municipalities'), dict)
            or not isinstance(data.get('files'), list) or len(data['files']) != 240):
            raise ValueError('Catálogo NASA inválido ou incompleto.')
        return data
    except (OSError, ValueError, TypeError) as exc:
        raise DataUnavailable('O catálogo de projeções NASA não está disponível ou está incompleto.') from exc


MEMBER_KEYS = ('historical_temperature_c', 'projected_temperature_c', 'historical_precipitation_mm_year', 'projected_precipitation_mm_year', 'cell_longitude', 'cell_latitude')


def _finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _valid_municipality(municipality: object) -> bool:
    if not isinstance(municipality, dict):
        return False
    members = municipality.get('members')
    if not isinstance(members, list) or len(members) != 3 or not all(isinstance(member, dict) for member in members):
        return False
    if not all(isinstance(member.get('model'), str) for member in members) or {member['model'] for member in members} != EXPECTED_MODELS:
        return False
    return all(_finite_number(municipality.get(key)) for key in ('point_longitude', 'point_latitude')) and all(
        _finite_number(member.get(key)) for member in members for key in MEMBER_KEYS
    )


def nasa_projection_coverage() -> dict:
    data = _catalog()
    municipalities = data['municipalities']
    if not all(isinstance(data.get(key), str) and data[key] for key in ('source', 'scenario', 'future_period', 'generated_at')):
        raise DataUnavailable('Os metadados de cobertura do catálogo NASA estão incompletos.')
    available = sum(_valid_municipality(municipality) for municipality in municipalities.values())
    unavailable = None
    total = None
    if data['methodology_version'] == 'nasa-nex-national-1':
        missing = data.get('unavailable')
        if (not isinstance(missing, list) or not all(isinstance(code, str) and len(code) == 7 and code.isascii() and code.isdigit() for code in missing)
            or len(missing) != len(set(missing)) or set(missing).intersection(municipalities)
            or not all(isinstance(code, str) and len(code) == 7 and code.isascii() and code.isdigit() for code in municipalities)):
            raise DataUnavailable('A cobertura do catálogo nacional NASA está incompleta ou inválida.')
        unavailable = len(missing) + len(municipalities) - available
        total = available + unavailable
    return {
        'available': available,
        'unavailable': unavailable,
        'total': total,
        'scope': 'national' if total is not None else 'pilot',
        'source': data['source'],
        'scenario': data['scenario'],
        'future_period': data['future_period'],
        'generated_at': data['generated_at'],
    }


def nasa_projection(ibge_id: str) -> dict:
    data = _catalog()
    municipality = data['municipalities'].get(ibge_id)
    if not municipality:
        raise ResourceNotFound('Não há projeção NASA válida disponível para este município.')
    if not _valid_municipality(municipality):
        raise DataUnavailable('Os dados NASA deste município estão incompletos ou inválidos.')
    members = municipality['members']
    keys = MEMBER_KEYS
    enriched = [{**member, 'temperature_change_c': member['projected_temperature_c'] - member['historical_temperature_c'], 'precipitation_change_mm_year': member['projected_precipitation_mm_year'] - member['historical_precipitation_mm_year']} for member in members]
    average = {key: fmean(member[key] for member in enriched) for key in (*keys[:4], 'temperature_change_c', 'precipitation_change_mm_year')}
    return {
        'ibge_id': ibge_id,
        'location': {'longitude': municipality['point_longitude'], 'latitude': municipality['point_latitude'], 'method': 'Ponto interior derivado da malha municipal IBGE 2025; não representa a média do município.'},
        'source': {key: data[key] for key in ('source', 'source_url', 'reference_period', 'future_period', 'scenario', 'resolution', 'methodology_version', 'generated_at', 'files')},
        'average': average,
        'members': enriched,
        'notice': ('Piloto limitado a João Monlevade e Belo Horizonte. ' if data['methodology_version'] == 'nasa-nex-pilot-1' else 'Cobertura nacional sujeita à disponibilidade de dados válidos. ') + 'Cenário SSP2-4.5 e período 2041–2060. Dados de célula de 0,25 grau; referência histórica simulada por cada modelo, não observações. As projeções não são previsões meteorológicas e não foram validadas com observações locais.',
    }
