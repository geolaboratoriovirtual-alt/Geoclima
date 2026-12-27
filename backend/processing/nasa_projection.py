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
        raise DataUnavailable('O catálogo do piloto de projeções NASA não está disponível ou está incompleto.') from exc


def nasa_projection(ibge_id: str) -> dict:
    data = _catalog()
    municipality = data['municipalities'].get(ibge_id)
    if not municipality:
        raise ResourceNotFound('Não há projeção NASA válida disponível para este município.')
    members = municipality.get('members', [])
    keys = ('historical_temperature_c', 'projected_temperature_c', 'historical_precipitation_mm_year', 'projected_precipitation_mm_year', 'cell_longitude', 'cell_latitude')
    if (len(members) != 3 or {member.get('model') for member in members} != EXPECTED_MODELS
        or any(not isinstance(member.get(key), (int, float)) or isinstance(member.get(key), bool) or not math.isfinite(member[key]) for member in members for key in keys)):
        raise DataUnavailable('Os dados NASA deste município estão incompletos ou inválidos.')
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
