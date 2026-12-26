import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import rasterio
import shapefile
from pyproj import Transformer
from rasterio.windows import Window, from_bounds
from shapely.errors import GEOSException
from shapely.geometry import box, shape
from shapely.ops import transform

from backend.processing.enso_pilot import pilot_result, run
from backend.processing.local_data import MUNICIPALITIES, _crs, _shape_ready
from backend.processing.prepare_enso_pilot import PILOTS, _write

EXCLUDED = {'4300001', '4300002'}
REGIONS = {
    **dict.fromkeys(['AC', 'AP', 'AM', 'PA', 'RO', 'RR', 'TO'], 'Norte'),
    **dict.fromkeys(['AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE'], 'Nordeste'),
    **dict.fromkeys(['DF', 'GO', 'MT', 'MS'], 'Centro-Oeste'),
    **dict.fromkeys(['ES', 'MG', 'RJ', 'SP'], 'Sudeste'),
    **dict.fromkeys(['PR', 'RS', 'SC'], 'Sul'),
}


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path: Path) -> tuple[dict, str]:
    content = path.read_bytes()
    manifest = json.loads(content)
    if manifest.get('schema_version') != 1 or not isinstance(manifest.get('sources'), dict) or not isinstance(manifest.get('rasters'), list):
        raise ValueError('Manifesto climático inválido.')
    seen = set()
    for variable, unit in (('rainfall', 'mm/month'), ('temperature', 'degC')):
        source = manifest['sources'].get(variable)
        if not isinstance(source, dict) or any(not isinstance(source.get(key), str) or not source[key].strip() for key in ('name', 'url', 'version', 'retrieved_at')) or source.get('unit') != unit:
            raise ValueError(f'Metadados ou unidade ausentes para {variable}.')
    for item in manifest['rasters']:
        variable, month = item.get('variable'), item.get('month')
        if variable not in ('rainfall', 'temperature') or not isinstance(month, str) or len(month) != 7 or month[4] != '-' or not month[:4].isdigit() or not month[5:].isdigit() or not (1981 <= int(month[:4]) <= 2024 and 1 <= int(month[5:]) <= 12):
            raise ValueError('Variável ou mês do raster inválido.')
        if (variable, month) in seen:
            raise ValueError('Raster mensal duplicado.')
        seen.add((variable, month))
        raster_path = (path.parent / item['path']).resolve()
        if _hash(raster_path) != item.get('sha256'):
            raise ValueError(f'Hash divergente: {raster_path.name}.')
        item['resolved_path'] = str(raster_path)
    return manifest, hashlib.sha256(content).hexdigest()


def municipal_catalog(root: Path) -> list[dict]:
    path = root / MUNICIPALITIES
    if not _shape_ready(path) or _crs(path).to_epsg() != 4674:
        raise ValueError('A malha IBGE 2025 completa em SIRGAS 2000 é necessária.')
    catalog = []
    codes = set()
    with shapefile.Reader(str(path), encoding='utf-8', encodingErrors='strict') as reader:
        for item in reader.iterShapeRecords():
            code = str(item.record['CD_MUN']).strip()
            if code in EXCLUDED:
                continue
            state = str(item.record['SIGLA_UF']).strip()
            if len(code) != 7 or not code.isdigit() or code in codes or state not in REGIONS:
                raise ValueError('Código municipal ou UF inválido na malha.')
            codes.add(code)
            geometry = shape(item.shape.__geo_interface__)
            catalog.append({'ibge_id': code, 'municipality': str(item.record['NM_MUN']).strip(), 'state': state, 'region': REGIONS[state], 'geometry': geometry})
    return sorted(catalog, key=lambda item: item['ibge_id'])


def zonal_mean(path: Path, geometry, variable: str) -> float | None:
    if geometry.is_empty or not geometry.is_valid:
        raise ValueError('Geometria municipal vazia ou inválida.')
    with rasterio.open(path) as dataset:
        if dataset.count != 1 or dataset.crs is None or dataset.crs.to_epsg() not in (4326, 4674) or dataset.transform.b != 0 or dataset.transform.d != 0 or dataset.transform.a <= 0 or dataset.transform.e >= 0:
            raise ValueError(f'Grade incompatível: {path.name}; use uma banda geográfica norte-sul em EPSG:4326 ou 4674.')
        project = Transformer.from_crs(4674, 6933, always_xy=True).transform
        if geometry.area <= 0:
            raise ValueError('Área municipal inválida.')
        if not box(*dataset.bounds).covers(geometry):
            return None
        bounds = from_bounds(*geometry.bounds, transform=dataset.transform)
        col_start = max(0, math.floor(bounds.col_off))
        row_start = max(0, math.floor(bounds.row_off))
        col_end = min(dataset.width, math.ceil(bounds.col_off + bounds.width))
        row_end = min(dataset.height, math.ceil(bounds.row_off + bounds.height))
        window = Window(col_start, row_start, col_end - col_start, row_end - row_start)
        values = dataset.read(1, window=window, masked=True)
        weighted = 0.0
        covered = 0.0
        for row in range(values.shape[0]):
            for col in range(values.shape[1]):
                left, top = dataset.transform @ (col_start + col, row_start + row)
                right, bottom = dataset.transform @ (col_start + col + 1, row_start + row + 1)
                intersection = geometry.intersection(box(left, bottom, right, top))
                if intersection.is_empty:
                    continue
                area = transform(project, intersection).area
                if area <= 0:
                    continue
                value = values[row, col]
                if np.ma.is_masked(value) or not math.isfinite(float(value)) or (variable == 'rainfall' and float(value) < 0):
                    return None
                weighted += float(value) * area
                covered += area
        if covered <= 0:
            return None
        return weighted / covered


def national_result(root: Path, pilot_root: Path, ibge_id: str) -> dict:
    pending = {'status': 'pending', 'message': 'Séries municipais e avaliação retrospectiva ainda não estão disponíveis neste ambiente.'}
    try:
        state = json.loads((root / ibge_id / 'status.json').read_text(encoding='utf-8'))
        series_path = root / ibge_id / 'series.json'
        result = json.loads((root / ibge_id / 'evaluation.json').read_text(encoding='utf-8'))
        series = json.loads(series_path.read_text(encoding='utf-8'))
        manifest_path = root / 'manifests' / f"{series.get('manifest_sha256', '')}.json"
        if state.get('status') == 'complete' and state.get('evaluation_sha256') == _hash(root / ibge_id / 'evaluation.json') and state.get('manifest_sha256') == series.get('manifest_sha256') and state.get('geometry_sha256') == series.get('geometry_sha256') and _hash(manifest_path) == series.get('manifest_sha256') and result.get('schema_version') == 1 and result.get('ibge_id') == ibge_id and result.get('series_sha256') == _hash(series_path) and result.get('oni', {}).get('sha256') == _hash(root / 'oni.ascii.txt'):
            return {'status': 'available', **result}
    except (OSError, ValueError, TypeError, KeyError):
        pass
    if ibge_id in PILOTS:
        return pilot_result(pilot_root, ibge_id)
    return pending


def process(root: Path, pilot_root: Path, manifest_path: Path, local_root: Path, start: int, limit: int) -> None:
    manifest, manifest_hash = load_manifest(manifest_path)
    catalog = municipal_catalog(local_root)
    if start < 0 or limit < 1:
        raise ValueError('O início deve ser não negativo e o tamanho do lote positivo.')
    oni_bytes = (pilot_root / 'oni.ascii.txt').read_bytes()
    oni_metadata = json.loads((pilot_root / 'oni_metadata.json').read_text(encoding='utf-8'))
    if hashlib.sha256(oni_bytes).hexdigest() != oni_metadata.get('sha256'):
        raise ValueError('A assinatura da série ONI não corresponde aos metadados.')
    root.mkdir(parents=True, exist_ok=True)
    manifest_copy = root / 'manifests' / f'{manifest_hash}.json'
    manifest_copy.parent.mkdir(parents=True, exist_ok=True)
    content = manifest_path.read_bytes()
    if hashlib.sha256(content).hexdigest() != manifest_hash:
        raise ValueError('O manifesto foi alterado durante a leitura.')
    from uuid import uuid4
    manifest_temporary = manifest_copy.with_suffix(f'.{uuid4().hex}.tmp')
    manifest_temporary.write_bytes(content)
    manifest_temporary.replace(manifest_copy)
    from backend.processing.enso_pilot import parse_oni
    parse_oni(oni_bytes.decode('ascii'))
    temporary = root / f'oni.{uuid4().hex}.tmp'
    temporary.write_bytes(oni_bytes)
    temporary.replace(root / 'oni.ascii.txt')
    _write(root / 'oni_metadata.json', oni_metadata)
    for item in catalog[start:start + limit]:
        code = item['ibge_id']
        geometry = item.pop('geometry')
        geometry_hash = hashlib.sha256(geometry.wkb).hexdigest()
        series_path = root / code / 'series.json'
        if national_result(root, root / '_no_pilot_fallback', code).get('status') == 'available' and series_path.exists():
            previous = json.loads(series_path.read_text(encoding='utf-8'))
            if previous.get('manifest_sha256') == manifest_hash and previous.get('geometry_sha256') == geometry_hash:
                print(f'{code}: já processado', flush=True)
                continue
        _write(root / code / 'status.json', {'status': 'processing', 'manifest_sha256': manifest_hash, 'geometry_sha256': geometry_hash})
        try:
            months = {variable: {} for variable in ('rainfall', 'temperature')}
            for raster in manifest['rasters']:
                months[raster['variable']][raster['month']] = zonal_mean(Path(raster['resolved_path']), geometry, raster['variable'])
            sources = {}
            for variable in months:
                source = manifest['sources'][variable]
                method = 'Média zonal ponderada pela área de interseção em EPSG:6933; mês ausente quando falta cobertura ou célula válida.' if months[variable] else 'Não disponível: nenhum raster mensal desta variável foi fornecido.'
                sources[variable] = {'name': f"{source['name']} ({source['version']})", 'url': source['url'], 'method': method, 'retrieved_at': ([source['retrieved_at']] if variable == 'rainfall' else source['retrieved_at']) if months[variable] else ([] if variable == 'rainfall' else None)}
            _write(series_path, {**item, **months, 'geometry_sha256': geometry_hash, 'manifest_sha256': manifest_hash, 'sources': sources})
            result = run(root, code, national=True)
            result['method']['version'] = 'enso-nacional-experimental-v1'
            result['method']['manifest_sha256'] = manifest_hash
            result['method']['geometry_sha256'] = geometry_hash
            result['limitations'][-1] = 'A versão, a disponibilidade histórica e a licença dos rasters de entrada devem ser verificadas na fonte informada.'
            evaluation_path = root / code / 'evaluation.json'
            _write(evaluation_path, result)
            has_samples = any(result['variables'][variable]['reports'][period]['models']['A']['count'] > 0 for variable in months for period in ('development', 'holdout'))
            _write(root / code / 'status.json', {'status': 'complete' if has_samples else 'pending', 'evaluation_sha256': _hash(evaluation_path), 'manifest_sha256': manifest_hash, 'geometry_sha256': geometry_hash})
            print(f"{code}: {'avaliação retrospectiva salva' if has_samples else 'dados insuficientes para avaliação'}", flush=True)
        except (OSError, ValueError, KeyError, rasterio.errors.RasterioError, GEOSException, np.linalg.LinAlgError) as error:
            _write(root / code / 'status.json', {'status': 'error', 'message': str(error), 'manifest_sha256': manifest_hash, 'geometry_sha256': geometry_hash})
            print(f'{code}: falha: {error}', flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description='Processar lotes municipais de rasters mensais para pesquisa ENSO.')
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--local-data-dir', type=Path, default=Path('Dados Geo clima'))
    parser.add_argument('--output-dir', type=Path, default=Path('data/processed/enso_national'))
    parser.add_argument('--oni-dir', type=Path, default=Path('data/processed/enso_pilot'))
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--limit', type=int, default=10)
    args = parser.parse_args()
    process(args.output_dir, args.oni_dir, args.manifest, args.local_data_dir, args.start, args.limit)


if __name__ == '__main__':
    main()
