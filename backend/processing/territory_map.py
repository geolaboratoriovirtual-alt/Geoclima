import json
import logging
import os
import time
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

import shapefile
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import transform, unary_union

from backend.errors import DataUnavailable
from backend.processing.local_data import MUNICIPALITIES, _crs, _shape_ready, _signature

logger = logging.getLogger(__name__)

STATE_CODES = {
    'RO': '11', 'AC': '12', 'AM': '13', 'RR': '14', 'PA': '15', 'AP': '16', 'TO': '17',
    'MA': '21', 'PI': '22', 'CE': '23', 'RN': '24', 'PB': '25', 'PE': '26', 'AL': '27',
    'SE': '28', 'BA': '29', 'MG': '31', 'ES': '32', 'RJ': '33', 'SP': '35', 'PR': '41',
    'SC': '42', 'RS': '43', 'MS': '50', 'MT': '51', 'GO': '52', 'DF': '53',
}
STATE_NAMES = {
    'RO': 'Rondônia', 'AC': 'Acre', 'AM': 'Amazonas', 'RR': 'Roraima', 'PA': 'Pará', 'AP': 'Amapá', 'TO': 'Tocantins',
    'MA': 'Maranhão', 'PI': 'Piauí', 'CE': 'Ceará', 'RN': 'Rio Grande do Norte', 'PB': 'Paraíba', 'PE': 'Pernambuco',
    'AL': 'Alagoas', 'SE': 'Sergipe', 'BA': 'Bahia', 'MG': 'Minas Gerais', 'ES': 'Espírito Santo', 'RJ': 'Rio de Janeiro',
    'SP': 'São Paulo', 'PR': 'Paraná', 'SC': 'Santa Catarina', 'RS': 'Rio Grande do Sul', 'MS': 'Mato Grosso do Sul',
    'MT': 'Mato Grosso', 'GO': 'Goiás', 'DF': 'Distrito Federal',
}
STATE_SIMPLIFY = 0.05
STATE_PRE_SIMPLIFY = 0.03
MUNICIPAL_SIMPLIFY = 0.002
_GENERATION_LOCK = Lock()


def _polygons(shp: Any) -> MultiPolygon | Polygon | None:
    points = shp.points
    parts = list(shp.parts) + [len(points)]
    shells: list[list[tuple[float, float]]] = []
    holes: list[list[tuple[float, float]]] = []
    for start, end in zip(parts, parts[1:]):
        ring = points[start:end]
        if len(ring) < 4:
            continue
        if ring[0] != ring[-1]:
            ring = list(ring) + [ring[0]]
        if Polygon(ring).exterior.is_ccw:
            holes.append(ring)
        else:
            shells.append(ring)
    if not shells:
        return None
    polygons = []
    for shell in shells:
        assigned = [hole for hole in holes if Polygon(shell).contains(Polygon(hole).representative_point())]
        polygon = Polygon(shell, assigned) if assigned else Polygon(shell)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        if not polygon.is_empty:
            polygons.append(polygon)
    if not polygons:
        return None
    return polygons[0] if len(polygons) == 1 else MultiPolygon(polygons)


def _read_municipalities(shp_path: Path) -> list[dict[str, Any]]:
    municipalities = []
    with shapefile.Reader(str(shp_path), encoding='utf-8', encodingErrors='strict') as reader:
        for item in reader.iterShapeRecords():
            geometry = _polygons(item.shape)
            if geometry is None or geometry.is_empty:
                continue
            municipalities.append({
                'code': str(item.record['CD_MUN']).strip(),
                'name': str(item.record['NM_MUN']).strip(),
                'uf': str(item.record['SIGLA_UF']).strip(),
                'geometry': geometry,
            })
    return municipalities


def _render(shp_path: Path, state: str | None, signature: tuple) -> bytes:
    from pyproj import Transformer

    municipalities = _read_municipalities(shp_path)
    to_wgs84 = Transformer.from_crs(4674, 4326, always_xy=True).transform
    features = []
    if state is None:
        by_state: dict[str, list[Any]] = {}
        for municipality in municipalities:
            if municipality['uf'] not in STATE_CODES:
                logger.warning("UF desconhecida na malha local: %s", municipality['uf'])
                continue
            by_state.setdefault(municipality['uf'], []).append(municipality['geometry'])
        for uf, geometries in sorted(by_state.items()):
            simplified = [geometry.simplify(STATE_PRE_SIMPLIFY, preserve_topology=True) for geometry in geometries]
            merged = unary_union(simplified).simplify(STATE_SIMPLIFY, preserve_topology=True)
            if merged.is_empty:
                continue
            features.append({
                'type': 'Feature',
                'geometry': transform(to_wgs84, merged).__geo_interface__,
                'properties': {'codarea': STATE_CODES[uf], 'nome': STATE_NAMES[uf], 'uf': uf},
            })
        detail = 'Estados obtidos pela união dos municípios da malha local, simplificados para o panorama nacional.'
        simplification = STATE_SIMPLIFY
    else:
        for municipality in municipalities:
            if municipality['uf'] != state:
                continue
            simplified = municipality['geometry'].simplify(MUNICIPAL_SIMPLIFY, preserve_topology=True)
            features.append({
                'type': 'Feature',
                'geometry': transform(to_wgs84, simplified).__geo_interface__,
                'properties': {'codarea': municipality['code'], 'nome': municipality['name'], 'uf': municipality['uf']},
            })
        detail = 'Municípios da malha local, simplificados para seleção no mapa.'
        simplification = MUNICIPAL_SIMPLIFY
    document = {
        'type': 'FeatureCollection',
        'features': features,
        'metadata': {
            'source': 'Malha Municipal Digital do IBGE 2025, arquivo local BR_Municipios_2025.shp.',
            'shape_signature': list(signature),
            'simplification_degrees': simplification,
            'feature_count': len(features),
            'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'message': f'{detail} Geometria exclusivamente para visualização; não usar para medir áreas ou limites oficiais.',
        },
    }
    return json.dumps(document, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


@lru_cache(maxsize=6)
def _territory_bytes(cache_dir: str, state: str | None, signature: tuple) -> bytes:
    shp_path = Path(signature[0][0])
    cache_path = Path(cache_dir) / 'territory' / ('states.geojson' if state is None else f'municipalities_{state}.geojson')
    with _GENERATION_LOCK:
        if cache_path.is_file():
            try:
                document = json.loads(cache_path.read_bytes().decode('utf-8'))
                stored = document.get('metadata', {}).get('shape_signature')
                if stored == [list(item) for item in signature]:
                    return cache_path.read_bytes()
                logger.info('Cache do mapa territorial está desatualizado e será regenerado.')
            except (OSError, ValueError):
                logger.warning('Cache do mapa territorial está ilegível e será regenerado.')
        payload = _render(shp_path, state, signature)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = cache_path.with_suffix(f'.{os.getpid()}.tmp')
        temporary.write_bytes(payload)
        temporary.replace(cache_path)
        return payload


def territory_geojson(root: Path, cache_dir: Path, state: str | None) -> bytes:
    if state is not None and state not in STATE_CODES:
        raise DataUnavailable('UF não reconhecida na malha municipal local.')
    shp_path = root / MUNICIPALITIES
    if not _shape_ready(shp_path):
        raise DataUnavailable('Malha municipal local incompleta para desenhar o mapa.')
    if _crs(shp_path).to_epsg() != 4674:
        raise DataUnavailable('A malha municipal local precisa estar em SIRGAS 2000 (EPSG:4674).')
    signature = tuple(_signature(shp_path.with_suffix(ext)) for ext in ('.shp', '.shx', '.dbf', '.prj'))
    return _territory_bytes(str(cache_dir), state, signature)
