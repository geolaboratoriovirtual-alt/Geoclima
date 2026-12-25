import argparse
import json
import math
import os
import tempfile
from contextlib import ExitStack
from pathlib import Path

import shapefile
from pyproj import Transformer
from shapely.geometry import shape

from backend.processing.climate_analog import BANDS, BASE_HASHES, CATALOG, checked_raster, shape_signature
from backend.processing.local_data import MUNICIPALITIES, _crs, _shape_ready

ROOT = Path(__file__).resolve().parents[2]


def prepare(local_root: Path, climate_root: Path, output: Path) -> dict:
    municipality_path = local_root / MUNICIPALITIES
    if not _shape_ready(municipality_path) or _crs(municipality_path).to_epsg() != 4674:
        raise ValueError('A malha municipal precisa estar completa e em SIRGAS 2000.')
    signature = shape_signature(local_root)
    transformer = Transformer.from_crs(4674, 4326, always_xy=True)
    municipalities = []
    skipped = 0
    excluded_nonmunicipal = 0
    seen = set()
    with ExitStack() as stack:
        rasters = [stack.enter_context(checked_raster(climate_root / f'wc2.1_10m_bio_{band}.tif', BASE_HASHES[band], 1)) for band in BANDS]
        reader = stack.enter_context(shapefile.Reader(str(municipality_path), encoding='utf-8', encodingErrors='strict'))
        for item in reader.iterShapeRecords():
            code = str(item.record['CD_MUN']).strip()
            if len(code) != 7 or not code.isdigit() or code in seen:
                raise ValueError('Código municipal inválido ou duplicado na malha.')
            seen.add(code)
            if code in {'4300001', '4300002'}:
                excluded_nonmunicipal += 1
                continue
            try:
                geometry = shape(item.shape.__geo_interface__)
                if geometry.is_empty or not geometry.is_valid:
                    raise ValueError('Geometria inválida.')
                point = geometry.representative_point()
                coordinates = transformer.transform(point.x, point.y)
                values = [next(raster.sample([coordinates], masked=True))[0] for raster in rasters]
                if any(getattr(value, 'mask', False) or not math.isfinite(float(value)) for value in values):
                    raise ValueError('Dados ausentes na célula.')
                municipalities.append({'ibge_id': code, 'name': str(item.record['NM_MUN']).strip(), 'state': str(item.record['SIGLA_UF']).strip(), 'values': [float(value) for value in values]})
            except (ValueError, IndexError):
                skipped += 1
    if shape_signature(local_root) != signature:
        raise RuntimeError('A malha municipal mudou durante o processamento; repita a operação.')
    if len(municipalities) < 3:
        raise ValueError('Dados insuficientes para construir o catálogo.')
    payload = {'schema_version': 2, 'shape_signature': signature, 'baseline_hashes': {str(key): value for key, value in BASE_HASHES.items()}, 'skipped_municipalities': skipped, 'excluded_nonmunicipal': excluded_nonmunicipal, 'municipalities': municipalities}
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=output.parent, suffix='.tmp', delete=False) as file:
            temporary = Path(file.name)
            json.dump(payload, file, ensure_ascii=False, separators=(',', ':'))
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {'municipalities': len(municipalities), 'skipped_municipalities': skipped, 'excluded_nonmunicipal': excluded_nonmunicipal}


def main() -> None:
    parser = argparse.ArgumentParser(description='Preparar catálogo exploratório de climas municipais históricos.')
    parser.add_argument('--local-root', type=Path, default=ROOT / 'Dados Geo clima')
    parser.add_argument('--climate-root', type=Path, default=ROOT / 'data' / 'raw' / 'worldclim')
    parser.add_argument('--output', type=Path, default=ROOT / 'data' / 'processed' / CATALOG)
    args = parser.parse_args()
    print(json.dumps(prepare(args.local_root, args.climate_root, args.output), ensure_ascii=False))


if __name__ == '__main__':
    main()
