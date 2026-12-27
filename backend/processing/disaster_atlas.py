import gzip
import json
from functools import lru_cache
from pathlib import Path

from backend.errors import DataUnavailable, ResourceNotFound

CATALOG = Path(__file__).resolve().parent.parent / 'data' / 'disaster_atlas_1991_2025.json.gz'
POINTS = Path(__file__).resolve().parent.parent / 'data' / 'municipal_points_2025.json'
FIELDS = ['event_date', 'registration_date', 'cobrade', 'type', 'group', 'status', 'protocol']
NOTICE = ('Registros históricos do Atlas, não alertas, medições de chuva ou previsão. '
          'Ausência de registros não comprova ausência de desastres. A situação é reproduzida da fonte; '
          'a conferência técnica não substitui validação independente dos registros.')


@lru_cache(maxsize=1)
def _catalog() -> dict:
    try:
        with gzip.open(CATALOG, 'rt', encoding='utf-8') as source:
            data = json.load(source)
        if (data.get('version') != 'atlas-1991-2025-v1.1' or data.get('fields') != FIELDS
            or not isinstance(data.get('municipalities'), dict) or not isinstance(data.get('excluded_by_municipality'), dict)
            or not all(isinstance(data.get(key), int) and data[key] >= 0 for key in ('source_rows', 'included_rows', 'excluded_rows', 'municipalities_with_records'))
            or data['source_rows'] != data['included_rows'] + data['excluded_rows']):
            raise ValueError('Catálogo incompatível ou incompleto.')
        return data
    except (OSError, EOFError, ValueError, TypeError, AttributeError) as exc:
        raise DataUnavailable('O catálogo do Atlas de Desastres não está disponível ou está incompleto.') from exc


@lru_cache(maxsize=1)
def _municipalities() -> dict:
    try:
        data = json.loads(POINTS.read_text(encoding='utf-8'))['points']
        if not isinstance(data, dict):
            raise ValueError('Catálogo territorial inválido.')
        return data
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise DataUnavailable('O catálogo territorial IBGE não está disponível.') from exc


def summary() -> dict:
    data = _catalog()
    return {**{key: data[key] for key in ('source', 'source_url', 'period', 'version', 'source_rows', 'included_rows', 'excluded_rows', 'municipalities_with_records')}, 'source_last_modified': data.get('source_last_modified'), 'source_sha256': data.get('source_sha256'), 'notice': NOTICE}


def municipality_records(ibge_id: str, start_year: int, end_year: int, disaster_type: str | None, page: int, page_size: int) -> dict:
    data = _catalog()
    if ibge_id not in _municipalities():
        raise ResourceNotFound('Município não encontrado no catálogo territorial IBGE 2025.')
    records = data['municipalities'].get(ibge_id, [])
    types = sorted({record[3] for record in records})
    filtered = [record for record in records if start_year <= int(record[0][:4]) <= end_year and (not disaster_type or record[3] == disaster_type)]
    start = (page - 1) * page_size
    return {
        'ibge_id': ibge_id,
        'items': [dict(zip(FIELDS, record)) for record in filtered[start:start + page_size]],
        'total': len(filtered),
        'excluded_for_ibge_code': data['excluded_by_municipality'].get(ibge_id, 0),
        'page': page,
        'page_size': page_size,
        'types': types,
        'filters': {'start_year': start_year, 'end_year': end_year, 'type': disaster_type},
        'source': summary(),
    }
