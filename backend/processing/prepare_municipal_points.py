import argparse
import hashlib
import json
import math
from pathlib import Path

import shapefile
from pyproj import Transformer
from shapely.geometry import shape

from backend.config import Settings
from backend.processing.local_data import MUNICIPALITIES, _crs, _shape_ready


def prepare(root: Path, output: Path) -> None:
    path = root / MUNICIPALITIES
    if not _shape_ready(path) or _crs(path).to_epsg() != 4674:
        raise ValueError('Malha municipal incompleta ou sem referência SIRGAS 2000 válida.')
    transformer = Transformer.from_crs(4674, 4326, always_xy=True)
    points = {}
    skipped = []
    seen = set()
    excluded = {'4300001', '4300002'}
    source_signature = [(path.with_suffix(ext).stat().st_size, path.with_suffix(ext).stat().st_mtime_ns) for ext in ('.shp', '.shx', '.dbf', '.prj')]
    with shapefile.Reader(str(path), encoding='utf-8', encodingErrors='strict') as reader:
        for item in reader.iterShapeRecords():
            code = str(item.record['CD_MUN']).strip()
            if len(code) != 7 or not code.isdigit() or code in seen:
                raise ValueError('Código territorial inválido ou duplicado na malha.')
            seen.add(code)
            if code in excluded:
                continue
            geometry = shape(item.shape.__geo_interface__)
            if geometry.is_empty or not geometry.is_valid:
                skipped.append(code)
                continue
            point = geometry.representative_point()
            longitude, latitude = transformer.transform(point.x, point.y)
            if not math.isfinite(longitude) or not math.isfinite(latitude) or not -180 <= longitude <= 180 or not -90 <= latitude <= 90:
                raise ValueError('Coordenadas territoriais inválidas na malha.')
            points[code] = [longitude, latitude]
    source_files = {}
    for extension in ('.shp', '.shx', '.dbf', '.prj'):
        source_path = path.with_suffix(extension)
        digest = hashlib.sha256()
        with source_path.open('rb') as file:
            for block in iter(lambda: file.read(1024 * 1024), b''):
                digest.update(block)
        source_files[source_path.name] = digest.hexdigest()
    if source_signature != [(path.with_suffix(ext).stat().st_size, path.with_suffix(ext).stat().st_mtime_ns) for ext in ('.shp', '.shx', '.dbf', '.prj')]:
        raise RuntimeError('A malha municipal mudou durante o processamento; repita a operação.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({
        'source': 'IBGE - Malha Municipal Digital 2025',
        'source_url': 'https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais.html',
        'license': 'CC BY 4.0',
        'method': 'Ponto interior calculado da geometria de cada território em SIRGAS 2000 e transformado para WGS84; não é necessariamente a sede nem uma média municipal.',
        'source_sha256': source_files,
        'skipped_invalid': skipped,
        'excluded_nonmunicipal': sorted(excluded),
        'points': points,
    }, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'{len(points)} pontos preparados; {len(skipped)} geometrias indisponíveis.')


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(description='Prepara pontos internos da malha municipal IBGE para consultas leves.')
    parser.add_argument('--local-root', type=Path, default=settings.local_data_dir)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent.parent / 'data' / 'municipal_points_2025.json')
    args = parser.parse_args()
    prepare(args.local_root, args.output)


if __name__ == '__main__':
    main()
