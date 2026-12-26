import argparse
import calendar
import hashlib
import json
import math
import time
from uuid import uuid4
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import shapefile
from pyproj import Transformer
from shapely.geometry import box, mapping, shape
from shapely.ops import transform

from backend.processing.local_data import MUNICIPALITIES, _crs, _shape_ready

PILOTS = {
    '1501402': ('Belém', 'PA', 'Norte'),
    '2611606': ('Recife', 'PE', 'Nordeste'),
    '3106200': ('Belo Horizonte', 'MG', 'Sudeste'),
    '4314902': ('Porto Alegre', 'RS', 'Sul'),
    '5208707': ('Goiânia', 'GO', 'Centro-Oeste'),
}
ONI_URL = 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt'
CLIMATESERV = 'https://climateserv.servirglobal.net/api/'
ERA5_URL = 'https://archive-api.open-meteo.com/v1/archive'
CHUNKS = ((1981, 2000), (2001, 2020), (2021, 2024))


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f'.{uuid4().hex}.tmp')
    temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    temporary.replace(path)


def _geometries(root: Path) -> dict:
    path = root / MUNICIPALITIES
    if not _shape_ready(path) or _crs(path).to_epsg() != 4674:
        raise ValueError('A malha IBGE 2025 completa em SIRGAS 2000 é necessária.')
    project = Transformer.from_crs(4674, 4326, always_xy=True).transform
    geometries = {}
    with shapefile.Reader(str(path), encoding='utf-8', encodingErrors='strict') as reader:
        for item in reader.iterShapeRecords():
            code = str(item.record['CD_MUN']).strip()
            if code in PILOTS:
                geometry = transform(project, shape(item.shape.__geo_interface__))
                if geometry.is_empty or not geometry.is_valid:
                    raise ValueError(f'Geometria inválida para {code}.')
                geometries[code] = geometry
    if set(geometries) != set(PILOTS):
        raise ValueError('A malha não contém todos os municípios-piloto.')
    return geometries


def _cells(geometry) -> list[tuple[float, float, float]]:
    west, south, east, north = geometry.bounds
    equal_area = Transformer.from_crs(4326, 6933, always_xy=True).transform
    cells = []
    for latitude_index in range(math.floor((south - .05) * 10), math.ceil((north + .05) * 10) + 1):
        for longitude_index in range(math.floor((west - .05) * 10), math.ceil((east + .05) * 10) + 1):
            latitude, longitude = latitude_index / 10, longitude_index / 10
            intersection = geometry.intersection(box(longitude - .05, latitude - .05, longitude + .05, latitude + .05))
            if not intersection.is_empty:
                area = transform(equal_area, intersection).area
                if area > 0:
                    cells.append((latitude, longitude, area))
    if not cells:
        raise ValueError('Não há célula ERA5-Land intersectando o município.')
    return cells


def _fetch_oni(client: httpx.Client, destination: Path) -> None:
    response = client.get(ONI_URL)
    response.raise_for_status()
    content = response.content
    lines = content.decode('ascii').splitlines()
    if not lines or lines[0].split() != ['SEAS', 'YR', 'TOTAL', 'ANOM']:
        raise ValueError('Formato inesperado do índice NOAA ONI.')
    destination.mkdir(parents=True, exist_ok=True)
    temporary = destination / f'oni.{uuid4().hex}.tmp'
    temporary.write_bytes(content)
    temporary.replace(destination / 'oni.ascii.txt')
    _write(destination / 'oni_metadata.json', {'url': ONI_URL, 'retrieved_at': datetime.now(timezone.utc).isoformat(), 'sha256': hashlib.sha256(content).hexdigest(), 'last_modified': response.headers.get('last-modified'), 'revision_notice': 'Série histórica revisada; não é arquivo de versões disponíveis em tempo real.'})


def _rain(client: httpx.Client, geometry, start: int, end: int) -> dict:
    payload = {'datatype': 0, 'begintime': f'01/01/{start}', 'endtime': f'12/31/{end}', 'intervaltype': 0, 'operationtype': 5, 'geometry': json.dumps(mapping(geometry), separators=(',', ':'))}
    response = client.post(CLIMATESERV + 'submitDataRequest/', data=payload)
    response.raise_for_status()
    job = response.json()
    if not isinstance(job, list) or len(job) != 1 or not isinstance(job[0], str) or len(job[0]) != 36:
        raise ValueError(f'ClimateSERV não aceitou o processamento: {str(job)[:200]}')
    deadline = time.monotonic() + 1800
    while time.monotonic() < deadline:
        progress = client.get(CLIMATESERV + 'getDataRequestProgress/', params={'id': job[0]})
        progress.raise_for_status()
        status = progress.json()
        if not isinstance(status, list) or not status or not isinstance(status[0], (int, float)) or status[0] < 0:
            raise ValueError(f'ClimateSERV informou falha no trabalho {job[0]}.')
        if status[0] >= 100:
            break
        time.sleep(10)
    else:
        raise TimeoutError(f'ClimateSERV não concluiu o trabalho {job[0]} em 30 minutos.')
    result = client.get(CLIMATESERV + 'getDataFromRequest/', params={'id': job[0]})
    result.raise_for_status()
    rows = result.json().get('data')
    if not isinstance(rows, list):
        raise ValueError('Resposta ClimateSERV sem série diária.')
    daily = {}
    for row in rows:
        try:
            day = date(int(row['year']), int(row['month']), int(row['day']))
            value = float(row['value']['avg'])
        except (KeyError, TypeError, ValueError):
            continue
        if day.year < start or day.year > end or day in daily:
            raise ValueError('Datas duplicadas ou fora do período em ClimateSERV.')
        daily[day] = value if math.isfinite(value) and 0 <= value < 2000 else None
    months = {}
    for year in range(start, end + 1):
        for month in range(1, 13):
            values = [daily.get(date(year, month, day)) for day in range(1, calendar.monthrange(year, month)[1] + 1)]
            months[f'{year:04d}-{month:02d}'] = sum(values) if all(value is not None for value in values) else None
    return {'months': months, 'job_id': job[0], 'received_days': len(daily), 'retrieved_at': datetime.now(timezone.utc).isoformat()}


def _temperature(client: httpx.Client, geometry) -> dict:
    cells = _cells(geometry)
    daily_weighted = defaultdict(float)
    daily_area = defaultdict(float)
    total_area = sum(cell[2] for cell in cells)
    for offset in range(0, len(cells), 5):
        batch = cells[offset:offset + 5]
        params = {'latitude': ','.join(str(cell[0]) for cell in batch), 'longitude': ','.join(str(cell[1]) for cell in batch), 'elevation': ','.join('nan' for cell in batch), 'cell_selection': 'nearest', 'start_date': '1981-01-01', 'end_date': '2024-12-31', 'daily': 'temperature_2m_mean', 'models': 'era5_land', 'timezone': 'GMT'}
        response = client.get(ERA5_URL, params=params)
        response.raise_for_status()
        outputs = response.json()
        outputs = outputs if isinstance(outputs, list) else [outputs]
        if len(outputs) != len(batch):
            raise ValueError('Número inesperado de células ERA5-Land na resposta.')
        for (latitude, longitude, area), output in zip(batch, outputs, strict=True):
            if abs(output['latitude'] - latitude) > .01 or abs(output['longitude'] - longitude) > .01 or output['daily_units']['temperature_2m_mean'] != '°C':
                raise ValueError('A célula ou unidade ERA5-Land não corresponde à grade solicitada.')
            for day, value in zip(output['daily']['time'], output['daily']['temperature_2m_mean'], strict=True):
                if value is not None and math.isfinite(float(value)) and -90 < float(value) < 65:
                    daily_weighted[day] += float(value) * area
                    daily_area[day] += area
        time.sleep(.25)
    months = {}
    for year in range(1981, 2025):
        for month in range(1, 13):
            days = [date(year, month, day).isoformat() for day in range(1, calendar.monthrange(year, month)[1] + 1)]
            values = [daily_weighted[day] / total_area if abs(daily_area[day] - total_area) <= total_area * 1e-8 else None for day in days]
            months[f'{year:04d}-{month:02d}'] = sum(values) / len(values) if all(value is not None for value in values) else None
    return {'months': months, 'cell_count': len(cells), 'retrieved_at': datetime.now(timezone.utc).isoformat()}


def main() -> None:
    parser = argparse.ArgumentParser(description='Preparar séries históricas ENSO para cinco municípios-piloto.')
    parser.add_argument('--local-data-dir', type=Path, default=Path('Dados Geo clima'))
    parser.add_argument('--output-dir', type=Path, default=Path('data/processed/enso_pilot'))
    parser.add_argument('--municipality', choices=list(PILOTS), action='append')
    parser.add_argument('--rainfall-only', action='store_true', help='Preparar apenas chuva quando a fonte de temperatura não estiver disponível.')
    args = parser.parse_args()
    geometries = _geometries(args.local_data_dir)
    selected = args.municipality or list(PILOTS)
    with httpx.Client(timeout=httpx.Timeout(120, connect=30), follow_redirects=True) as client:
        _fetch_oni(client, args.output_dir)
        for code in selected:
            geometry = geometries[code]
            geometry_hash = hashlib.sha256(geometry.wkb).hexdigest()
            print(f'{PILOTS[code][0]}: preparando precipitação CHIRPS', flush=True)
            chunks = []
            for start, end in CHUNKS:
                path = args.output_dir / code / f'chirps_{start}_{end}.json'
                if not path.exists():
                    _write(path, {'geometry_sha256': geometry_hash, **_rain(client, geometry, start, end)})
                chunk = json.loads(path.read_text(encoding='utf-8'))
                if chunk.get('geometry_sha256') != geometry_hash:
                    raise ValueError('O resultado CHIRPS foi calculado com outra geometria municipal.')
                chunks.append(chunk)
            path = args.output_dir / code / 'era5_land.json'
            print(f'{PILOTS[code][0]}: preparando temperatura ERA5-Land', flush=True)
            if not path.exists() and not args.rainfall_only:
                _write(path, {'geometry_sha256': geometry_hash, **_temperature(client, geometry)})
            temperature = json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
            if temperature is not None and temperature.get('geometry_sha256') != geometry_hash:
                raise ValueError('O resultado ERA5-Land foi calculado com outra geometria municipal.')
            _write(args.output_dir / code / 'series.json', {'ibge_id': code, 'municipality': PILOTS[code][0], 'state': PILOTS[code][1], 'region': PILOTS[code][2], 'geometry_sha256': geometry_hash, 'rainfall': {key: value for chunk in chunks for key, value in chunk['months'].items()}, 'temperature': temperature['months'] if temperature else {}, 'sources': {'rainfall': {'name': 'UCSB CHIRPS via ClimateSERV, versão não informada pela API', 'url': 'https://climateserv.servirglobal.net/develop-api', 'method': 'Média espacial diária do serviço sobre a geometria municipal; soma mensal apenas com todos os dias disponíveis.', 'jobs': [chunk['job_id'] for chunk in chunks], 'retrieved_at': [chunk['retrieved_at'] for chunk in chunks]}, 'temperature': {'name': 'ERA5-Land via Open-Meteo', 'url': 'https://open-meteo.com/en/docs/historical-weather-api', 'method': 'Média diária das células de 0,1° ponderada pela área de interseção municipal em EPSG:6933; média mensal com todos os dias disponíveis.' if temperature else 'Não disponível: série de temperatura ainda não preparada.', 'cells': temperature['cell_count'] if temperature else None, 'retrieved_at': temperature['retrieved_at'] if temperature else None}}})
            print(f'{PILOTS[code][0]}: séries armazenadas', flush=True)


if __name__ == '__main__':
    main()
