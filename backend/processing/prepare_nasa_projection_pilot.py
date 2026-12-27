import argparse
import calendar
import hashlib
import io
import json
import math
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np
from scipy.io import netcdf_file

from backend.processing.climate_projection import _point_catalog

MODELS = ('ACCESS-CM2', 'MIROC6', 'MPI-ESM1-2-HR')
MUNICIPALITIES = ('3106200', '3136207')
EXPERIMENTS = {'historical': range(1995, 2015), 'ssp245': range(2041, 2061)}
BOUNDS = {'north': -19.75, 'south': -20.0, 'west': -44.125, 'east': -43.0}
BASE_URL = 'https://ds.nccs.nasa.gov/thredds/ncss/grid/AMES/NEX/GDDP-CMIP6'
CATALOG_URL = 'https://registry.opendata.aws/nex-gddp-cmip6/'


def extract_values(content: bytes, variable: str, year: int, points: dict[str, list[float]]) -> dict[str, dict]:
    with netcdf_file(io.BytesIO(content), mmap=False) as dataset:
        data = dataset.variables[variable]
        expected_unit = b'K' if variable == 'tas' else b'kg m-2 s-1'
        if data.units != expected_unit or data.dimensions != ('time', 'lat', 'lon'):
            raise ValueError(f'Unidades ou dimensões inesperadas: {variable} {year}.')
        latitude = np.asarray(dataset.variables['lat'].data, dtype=float)
        longitude = np.asarray(dataset.variables['lon'].data, dtype=float)
        times = dataset.variables['time']
        units = times.units.decode('ascii')
        match = re.fullmatch(r'days since (\d{4})-(\d{1,2})-(\d{1,2})(?: 00:00:00)?', units)
        if not match:
            raise ValueError(f'Unidade temporal inesperada: {units}.')
        origin = date(*(int(part) for part in match.groups()))
        actual_days = [origin + timedelta(days=math.floor(float(value))) for value in times.data]
        expected_days = [date(year, 1, 1) + timedelta(days=offset) for offset in range(366 if calendar.isleap(year) else 365)]
        if actual_days != expected_days:
            raise ValueError(f'Série diária incompleta ou calendário incompatível: {variable} {year}.')
        result = {}
        for ibge_id, (point_lon, point_lat) in points.items():
            lat_index = int(np.argmin(np.abs(latitude - point_lat)))
            lon_index = int(np.argmin(np.abs(longitude - (point_lon % 360))))
            if abs(latitude[lat_index] - point_lat) > 0.126 or abs(longitude[lon_index] - (point_lon % 360)) > 0.126:
                raise ValueError(f'Célula climática distante do ponto municipal: {ibge_id}.')
            values = np.asarray(data.data[:, lat_index, lon_index], dtype=float)
            if not np.all(np.isfinite(values)) or np.any(values == getattr(data, '_FillValue', float('nan'))):
                raise ValueError(f'Dados ausentes: {ibge_id} {variable} {year}.')
            if variable == 'tas':
                if np.any((values < 180) | (values > 340)):
                    raise ValueError(f'Temperatura inválida: {ibge_id} {year}.')
                annual = float(np.mean(values) - 273.15)
            else:
                if np.any((values < 0) | (values > 0.01)):
                    raise ValueError(f'Precipitação inválida: {ibge_id} {year}.')
                annual = float(np.sum(values) * 86400)
            result[ibge_id] = {'annual': annual, 'cell_latitude': float(latitude[lat_index]), 'cell_longitude': float(longitude[lon_index] - 360)}
        return result


def source_url(model: str, experiment: str, variable: str, year: int) -> str:
    filename = f'{variable}_day_{model}_{experiment}_r1i1p1f1_gn_{year}_v2.0.nc'
    return f'{BASE_URL}/{model}/{experiment}/r1i1p1f1/{variable}/{filename}'


def download_one(client: httpx.Client, cache_dir: Path, task: tuple, points: dict) -> dict:
    model, experiment, variable, year = task
    cache_file = cache_dir / f'{model}_{experiment}_{variable}_{year}.nc'
    url = source_url(model, experiment, variable, year)
    params = {**BOUNDS, 'var': variable, 'time_start': f'{year}-01-01T00:00:00Z', 'time_end': f'{year}-12-31T23:59:59Z', 'accept': 'netcdf3'}
    if cache_file.exists():
        content = cache_file.read_bytes()
        values = extract_values(content, variable, year, points)
    else:
        for attempt in range(3):
            try:
                response = client.get(url, params=params)
                response.raise_for_status()
                content = response.content
                values = extract_values(content, variable, year, points)
                cache_file.write_bytes(content)
                break
            except (httpx.HTTPError, ValueError, OSError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    return {'model': model, 'experiment': experiment, 'variable': variable, 'year': year, 'url': url, 'sha256_subset': hashlib.sha256(content).hexdigest(), 'retrieved_at': datetime.fromtimestamp(cache_file.stat().st_mtime, tz=timezone.utc).isoformat(), 'values': values}


def build_catalog(records: list[dict], points: dict[str, list[float]]) -> dict:
    expected_count = len(MODELS) * sum(len(years) for years in EXPERIMENTS.values()) * 2
    if len(records) != expected_count:
        raise ValueError('A coleta está incompleta; o catálogo não será publicado.')
    index = {(record['model'], record['experiment'], record['variable'], record['year']): record for record in records}
    if len(index) != expected_count:
        raise ValueError('Coleta contém registros duplicados.')
    municipalities = {}
    for ibge_id, point in points.items():
        members = []
        for model in MODELS:
            means = {}
            cell = None
            for experiment, years in EXPERIMENTS.items():
                for variable in ('tas', 'pr'):
                    series = [index[(model, experiment, variable, year)]['values'][ibge_id] for year in years]
                    cells = {(item['cell_longitude'], item['cell_latitude']) for item in series}
                    if len(cells) != 1 or (cell is not None and cell not in cells):
                        raise ValueError(f'Células inconsistentes: {ibge_id} {model}.')
                    cell = cells.pop()
                    means[(experiment, variable)] = sum(item['annual'] for item in series) / len(series)
            members.append({'model': model, 'historical_temperature_c': means[('historical', 'tas')], 'projected_temperature_c': means[('ssp245', 'tas')], 'historical_precipitation_mm_year': means[('historical', 'pr')], 'projected_precipitation_mm_year': means[('ssp245', 'pr')], 'cell_longitude': cell[0], 'cell_latitude': cell[1]})
        municipalities[ibge_id] = {'point_longitude': point[0], 'point_latitude': point[1], 'members': members}
    return {'source': 'NASA NEX-GDDP-CMIP6 v2.0', 'source_url': CATALOG_URL, 'reference_period': '1995-2014', 'future_period': '2041-2060', 'scenario': 'SSP2-4.5', 'resolution': '0,25 grau', 'methodology_version': 'nasa-nex-pilot-1', 'generated_at': datetime.now(timezone.utc).isoformat(), 'municipalities': municipalities, 'files': [{key: value for key, value in record.items() if key != 'values'} for record in sorted(records, key=lambda row: (row['model'], row['experiment'], row['variable'], row['year']))]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache-dir', type=Path, default=Path(tempfile.gettempdir()) / 'geoclima_nasa_nex_pilot')
    parser.add_argument('--output', type=Path, default=Path('backend/data/nasa_projection_pilot.json'))
    parser.add_argument('--workers', type=int, default=4, choices=range(1, 7))
    args = parser.parse_args()
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    catalog = _point_catalog()
    points = {ibge_id: catalog[ibge_id] for ibge_id in MUNICIPALITIES}
    tasks = [(model, experiment, variable, year) for model in MODELS for experiment, years in EXPERIMENTS.items() for variable in ('tas', 'pr') for year in years]
    records = []
    with httpx.Client(timeout=120, follow_redirects=True, limits=httpx.Limits(max_connections=args.workers)) as client:
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = [executor.submit(download_one, client, args.cache_dir, task, points) for task in tasks]
            for future in as_completed(futures):
                records.append(future.result())
                if len(records) % 20 == 0 or len(records) == len(tasks):
                    print(f'{len(records)}/{len(tasks)} arquivos verificados', flush=True)
    result = build_catalog(records, points)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    temporary.replace(args.output)
    print(f'Catálogo criado: {args.output}', flush=True)


if __name__ == '__main__':
    main()
