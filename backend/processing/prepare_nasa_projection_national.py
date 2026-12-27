import argparse
import calendar
import hashlib
import io
import json
import math
import os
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
from backend.processing.prepare_nasa_projection_pilot import CATALOG_URL, EXPERIMENTS, MODELS, source_url

METHOD = 'nasa-nex-national-1'


def point_digest(points: dict) -> str:
    return hashlib.sha256(json.dumps(points, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def extract_month(content: bytes, variable: str, year: int, month: int, points: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    with netcdf_file(io.BytesIO(content), mmap=False) as dataset:
        data = dataset.variables[variable]
        expected_unit = b'K' if variable == 'tas' else b'kg m-2 s-1'
        if data.units != expected_unit or data.dimensions != ('time', 'lat', 'lon'):
            raise ValueError('Unidades ou dimensões incompatíveis com os dados NASA.')
        times = dataset.variables['time']
        units = times.units.decode('ascii')
        match = re.fullmatch(r'days since (\d{4})-(\d{1,2})-(\d{1,2})(?: 00:00:00)?', units)
        if not match:
            raise ValueError('Unidade temporal incompatível.')
        origin = date(*(int(part) for part in match.groups()))
        days = calendar.monthrange(year, month)[1]
        expected = [date(year, month, 1) + timedelta(days=day) for day in range(days)]
        actual = [origin + timedelta(days=math.floor(float(value))) for value in times.data]
        if actual != expected:
            raise ValueError('Série diária mensal incompleta ou calendário incompatível.')
        latitudes = np.asarray(dataset.variables['lat'].data, dtype=float)
        longitudes = np.asarray(dataset.variables['lon'].data, dtype=float)
        coords = np.asarray(list(points.values()), dtype=float)
        lat_indexes = np.abs(latitudes[:, None] - coords[:, 1]).argmin(axis=0)
        lon_indexes = np.abs(longitudes[:, None] - (coords[:, 0] % 360)).argmin(axis=0)
        cell_latitudes = latitudes[lat_indexes]
        cell_longitudes = longitudes[lon_indexes] - 360
        nearby = (np.abs(cell_latitudes - coords[:, 1]) <= 0.126) & (np.abs(cell_longitudes - coords[:, 0]) <= 0.126)
        values = np.asarray(data.data[:, lat_indexes, lon_indexes], dtype=float)
        valid = nearby & np.all(np.isfinite(values), axis=0)
        valid &= np.all(values != getattr(data, '_FillValue', float('nan')), axis=0)
        valid &= np.all((values >= 180) & (values <= 340), axis=0) if variable == 'tas' else np.all((values >= 0) & (values <= 0.01), axis=0)
        sums = (np.sum(values, axis=0) - 273.15 * days) if variable == 'tas' else np.sum(values, axis=0) * 86400
        sums[~valid] = np.nan
        return sums, cell_latitudes, cell_longitudes


def cache_path(cache_dir: Path, task: tuple) -> Path:
    model, experiment, variable, year, month = task
    return cache_dir / f'{model}_{experiment}_{variable}_{year}_{month:02d}.npz'


def read_cache(path: Path, task: tuple, digest: str, count: int) -> dict:
    with np.load(path, allow_pickle=False) as saved:
        metadata = json.loads(str(saved['metadata']))
        sums, latitudes, longitudes = (np.array(saved[name], dtype=float) for name in ('sums', 'latitudes', 'longitudes'))
    if metadata.get('method') != METHOD or metadata.get('points_sha256') != digest or metadata.get('task') != list(task):
        raise ValueError('Cache incompatível com a coleta atual.')
    if any(array.shape != (count,) for array in (sums, latitudes, longitudes)):
        raise ValueError('Dimensões inválidas no cache.')
    checksum = hashlib.sha256(sums.tobytes() + latitudes.tobytes() + longitudes.tobytes()).hexdigest()
    if metadata.get('values_sha256') != checksum:
        raise ValueError('Integridade do cache inválida.')
    return {'metadata': metadata, 'sums': sums, 'latitudes': latitudes, 'longitudes': longitudes}


def collect_one(client: httpx.Client, cache_dir: Path, task: tuple, points: dict, digest: str) -> dict:
    path = cache_path(cache_dir, task)
    if path.exists():
        return read_cache(path, task, digest, len(points))
    model, experiment, variable, year, month = task
    coordinates = np.asarray(list(points.values()), dtype=float)
    params = {
        'north': math.ceil(float(coordinates[:, 1].max()) + 0.25),
        'south': math.floor(float(coordinates[:, 1].min()) - 0.25),
        'west': math.floor(float(coordinates[:, 0].min()) - 0.25),
        'east': math.ceil(float(coordinates[:, 0].max()) + 0.25),
        'var': variable,
        'time_start': f'{year}-{month:02d}-01T00:00:00Z',
        'time_end': f'{year}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}T23:59:59Z',
        'accept': 'netcdf3',
    }
    url = source_url(model, experiment, variable, year)
    for attempt in range(3):
        try:
            response = client.get(url, params=params)
            response.raise_for_status()
            content = response.content
            sums, latitudes, longitudes = extract_month(content, variable, year, month, points)
            break
        except (httpx.HTTPError, ValueError, OSError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    metadata = {'method': METHOD, 'task': list(task), 'points_sha256': digest, 'url': url, 'params': params,
                'sha256_subset': hashlib.sha256(content).hexdigest(), 'retrieved_at': datetime.now(timezone.utc).isoformat(),
                'values_sha256': hashlib.sha256(sums.tobytes() + latitudes.tobytes() + longitudes.tobytes()).hexdigest()}
    with tempfile.NamedTemporaryFile(dir=cache_dir, suffix='.npz', delete=False) as temp:
        temporary = Path(temp.name)
    try:
        np.savez_compressed(temporary, metadata=json.dumps(metadata), sums=sums, latitudes=latitudes, longitudes=longitudes)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return {'metadata': metadata, 'sums': sums, 'latitudes': latitudes, 'longitudes': longitudes}


def create_catalog(cache_dir: Path, points: dict) -> dict:
    digest = point_digest(points)
    ids = list(points)
    annual = {}
    cells = {}
    files = []
    for model in MODELS:
        for experiment, years in EXPERIMENTS.items():
            for variable in ('tas', 'pr'):
                for year in years:
                    total = np.zeros(len(ids), dtype=float)
                    subsets = []
                    for month in range(1, 13):
                        record = read_cache(cache_path(cache_dir, (model, experiment, variable, year, month)), (model, experiment, variable, year, month), digest, len(ids))
                        total += record['sums']
                        cell = (record['latitudes'], record['longitudes'])
                        if model in cells and (not np.array_equal(cells[model][0], cell[0]) or not np.array_equal(cells[model][1], cell[1])):
                            raise ValueError(f'Células inconsistentes para {model}.')
                        cells[model] = cell
                        subsets.append({key: record['metadata'][key] for key in ('params', 'sha256_subset', 'retrieved_at')})
                    annual[(model, experiment, variable, year)] = total / (366 if calendar.isleap(year) else 365) if variable == 'tas' else total
                    files.append({'model': model, 'experiment': experiment, 'variable': variable, 'year': year, 'url': source_url(model, experiment, variable, year), 'subsets': subsets})
    municipalities = {}
    unavailable = []
    for index, ibge_id in enumerate(ids):
        members = []
        for model in MODELS:
            means = {}
            for experiment, years in EXPERIMENTS.items():
                for variable in ('tas', 'pr'):
                    values = np.asarray([annual[(model, experiment, variable, year)][index] for year in years])
                    means[(experiment, variable)] = float(np.mean(values))
            if not all(math.isfinite(value) for value in means.values()):
                break
            members.append({'model': model, 'historical_temperature_c': means[('historical', 'tas')], 'projected_temperature_c': means[('ssp245', 'tas')], 'historical_precipitation_mm_year': means[('historical', 'pr')], 'projected_precipitation_mm_year': means[('ssp245', 'pr')], 'cell_latitude': float(cells[model][0][index]), 'cell_longitude': float(cells[model][1][index])})
        if len(members) != len(MODELS):
            unavailable.append(ibge_id)
            continue
        municipalities[ibge_id] = {'point_longitude': points[ibge_id][0], 'point_latitude': points[ibge_id][1], 'members': members}
    return {'source': 'NASA NEX-GDDP-CMIP6 v2.0', 'source_url': CATALOG_URL, 'reference_period': '1995-2014', 'future_period': '2041-2060', 'scenario': 'SSP2-4.5', 'resolution': '0,25 grau', 'methodology_version': METHOD, 'generated_at': datetime.now(timezone.utc).isoformat(), 'municipalities': municipalities, 'unavailable': unavailable, 'files': files}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache-dir', type=Path, default=Path('data/processed/nasa_national'))
    parser.add_argument('--output', type=Path, default=Path('data/processed/nasa_projection_national.json'))
    parser.add_argument('--workers', type=int, default=2, choices=range(1, 5))
    args = parser.parse_args()
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    points = dict(sorted(_point_catalog().items()))
    digest = point_digest(points)
    tasks = [(model, experiment, variable, year, month) for model in MODELS for experiment, years in EXPERIMENTS.items() for variable in ('tas', 'pr') for year in years for month in range(1, 13)]
    with httpx.Client(timeout=120, follow_redirects=True, limits=httpx.Limits(max_connections=args.workers)) as client:
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = [executor.submit(collect_one, client, args.cache_dir, task, points, digest) for task in tasks]
            try:
                for count, future in enumerate(as_completed(futures), 1):
                    future.result()
                    if count % 20 == 0 or count == len(tasks):
                        print(f'{count}/{len(tasks)} recortes mensais verificados', flush=True)
            except Exception:
                for future in futures:
                    future.cancel()
                raise
    catalog = create_catalog(args.cache_dir, points)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.tmp')
    temporary.write_text(json.dumps(catalog, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(args.output)
    print(f"Catálogo criado: {len(catalog['municipalities'])} disponíveis; {len(catalog['unavailable'])} indisponíveis.", flush=True)


if __name__ == '__main__':
    main()
