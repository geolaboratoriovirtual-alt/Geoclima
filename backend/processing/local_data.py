import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore
from typing import Any
from zipfile import BadZipFile

import openpyxl
import shapefile
from pyproj import CRS, Transformer
from shapely.errors import GEOSException
from shapely.geometry import mapping, shape
from shapely.ops import transform

from backend.errors import BackendError, DataUnavailable

logger = logging.getLogger(__name__)
MUNICIPALITIES = Path('BR_Municipios_2025/BR_Municipios_2025.shp')
VEGETATION = Path('vegetação_area/vege_area.shp')
SOILS = Path('SHAPE.sigeo.solos.de.acordo.SBCS/solos sbcs ibge.shp')
POPULATION = Path('POP2026_20261029.xlsx')
MAX_FEATURES = 350
MAX_BYTES = 1_000_000
_VEGETATION_SLOTS = BoundedSemaphore(2)
_SOIL_SLOTS = BoundedSemaphore(2)


def _signature(path: Path) -> tuple[str, int, int]:
    stat = path.stat()
    return str(path), stat.st_mtime_ns, stat.st_size


def _shape_ready(path: Path) -> bool:
    return all(path.with_suffix(ext).is_file() for ext in ('.shp', '.shx', '.dbf', '.prj'))


def _soil_ready(path: Path) -> bool:
    return path.is_file() and all(path.with_suffix(ext).is_file() for ext in ('.shx', '.dbf'))


@lru_cache(maxsize=4)
def _population_catalog(signature: tuple[str, int, int]) -> dict[str, dict[str, Any]]:
    book = openpyxl.load_workbook(signature[0], read_only=True, data_only=True)
    try:
        sheet = book['MUNICÍPIOS']
        rows = iter(sheet.iter_rows(values_only=True))
        title = next(rows, ())
        header = next(rows, ())
        expected = ('UF', 'COD. UF', 'COD. MUNIC', 'NOME DO MUNICÍPIO', 'POPULAÇÃO ESTIMADA')
        if not title or '1º DE JULHO DE 2026' not in str(title[0]).upper() or tuple(header[:5]) != expected:
            raise ValueError('Título, período ou colunas da planilha local não correspondem à estimativa de 2026.')
        records: dict[str, dict[str, Any]] = {}
        notes: dict[str, str] = {}
        for row in rows:
            values = list(row[:6]) + [None] * max(0, 6 - len(row))
            state, state_code, municipal_code, name, population, marker = values[:6]
            if isinstance(state, str) and re.match(r'^\(\d+\)', state.strip()):
                notes[state.strip().split(')', 1)[0] + ')'] = state.strip()
            if not str(state_code or '').isdigit() or not str(municipal_code or '').isdigit():
                continue
            code = f'{int(state_code):02d}{int(municipal_code):05d}'
            if len(code) != 7 or code in records:
                raise ValueError('Código municipal inválido ou duplicado na planilha.')
            if not isinstance(population, int) or isinstance(population, bool) or population < 0:
                continue
            records[code] = {'value': population, 'state': str(state), 'name': str(name), 'note_marker': str(marker).strip() if marker else None}
        for record in records.values():
            record['note'] = notes.get(record['note_marker'])
        return records
    finally:
        book.close()


@lru_cache(maxsize=4)
def _area_catalog(signature: tuple[str, int, int]) -> dict[str, dict[str, Any]]:
    with shapefile.Reader(dbf=signature[0], encoding='utf-8', encodingErrors='strict') as reader:
        records = {}
        for row in reader.iterRecords():
            code = str(row['CD_MUN']).strip()
            if code in records:
                raise ValueError('Código municipal duplicado na malha.')
            area = row['AREA_KM2']
            records[code] = {'area_km2': float(area) if isinstance(area, (int, float)) and area > 0 else None, 'name': str(row['NM_MUN']).strip(), 'state': str(row['SIGLA_UF']).strip()}
        return records


def local_summary(root: Path, ibge_id: str) -> dict[str, Any]:
    population_path = root / POPULATION
    area_path = (root / MUNICIPALITIES).with_suffix('.dbf')
    population = None
    area = None
    warnings = []
    municipality_shape = root / MUNICIPALITIES
    municipality_shape_valid = False
    if _shape_ready(municipality_shape):
        try:
            municipality_shape_valid = _crs(municipality_shape).to_epsg() == 4674
        except DataUnavailable:
            pass
    if population_path.is_file():
        try:
            population = _population_catalog(_signature(population_path)).get(ibge_id)
        except (OSError, ValueError, KeyError, BadZipFile, openpyxl.utils.exceptions.InvalidFileException):
            logger.exception('Não foi possível ler a planilha local de população')
            warnings.append('A planilha local de população não pôde ser lida ou validada.')
    if area_path.is_file():
        try:
            area = _area_catalog(_signature(area_path)).get(ibge_id)
        except (OSError, ValueError, KeyError, shapefile.ShapefileException, UnicodeError):
            logger.exception('Não foi possível ler a tabela da malha local')
            warnings.append('A tabela de áreas da malha local não pôde ser lida ou validada.')
    density = None
    if population and area and area['area_km2'] and population['state'] == area['state']:
        density = population['value'] / area['area_km2']
    elif population and area and population['state'] != area['state']:
        warnings.append('UF divergente entre a planilha e a malha; densidade não calculada.')
    return {
        'ibge_id': ibge_id,        'population': {'value': population['value'], 'reference_date': '2026-07-01', 'source': 'Planilha local atribuída ao IBGE', 'file': POPULATION.name, 'note_marker': population['note_marker'], 'note': population['note']} if population else None,
        'area': {'value_km2': area['area_km2'], 'reference_year': 2025, 'source': 'Malha Municipal Digital IBGE 2025', 'file': MUNICIPALITIES.name} if area and area['area_km2'] else None,
        'density': {'value_per_km2': density, 'method': 'População estimada de 2026 dividida pela área territorial da malha de 2025; não é a densidade do Censo 2022.'} if density is not None else None,
        'vegetation_available': _shape_ready(root / VEGETATION) and _shape_ready(root / MUNICIPALITIES),
        'soil_available': _soil_ready(root / SOILS) and _shape_ready(root / MUNICIPALITIES),
        'quality_checks': [
            {'dataset': 'Malha municipal', 'origin': 'IBGE 2025', 'date': '2025', 'resolution': 'Escala da fonte não registrada nesta cópia', 'spatial_compatibility': 'SIRGAS 2000 (EPSG:4674), conferido' if municipality_shape_valid else 'Malha completa ausente ou referência espacial inválida', 'status': 'disponível' if municipality_shape_valid else 'não disponível'},
            {'dataset': 'Vegetação e uso', 'origin': 'Instituição não confirmada', 'date': 'Não disponível', 'resolution': 'Escala não disponível', 'spatial_compatibility': 'Coordenadas geográficas; datum não validado nesta cópia; recorte simplificado', 'status': 'disponível para visualização' if _shape_ready(root / VEGETATION) else 'não disponível'},
            {'dataset': 'Solos SBCS', 'origin': 'Arquivo local atribuído ao SIGEO/IBGE', 'date': 'Não disponível', 'resolution': 'Escala não disponível', 'spatial_compatibility': 'SIRGAS 2000 inferido; .prj ausente', 'status': 'disponível para exploração' if _soil_ready(root / SOILS) else 'não disponível'},
            {'dataset': 'Inundação', 'origin': 'KMZ fornecidos; origem e atualização não verificadas', 'date': 'Não disponível', 'resolution': 'Imagens WMS, sem resolução analítica confirmada', 'spatial_compatibility': 'Sem vetores validados para cálculo municipal', 'status': 'não disponível'},
            {'dataset': 'Validação de campo', 'origin': 'Vistoria técnica e estudo de engenharia', 'date': 'Não disponível', 'resolution': 'Não se aplica', 'spatial_compatibility': 'Não avaliada', 'status': 'não realizada'},
        ],
        'warnings': warnings,
    }


def _crs(path: Path) -> CRS:
    try:
        return CRS.from_wkt(path.with_suffix('.prj').read_text(encoding='utf-8'))
    except Exception as exc:
        raise DataUnavailable('Sistema de coordenadas da camada ausente ou inválido.') from exc


def vegetation_geojson(root: Path, ibge_id: str) -> dict[str, Any]:
    municipality_path = root / MUNICIPALITIES
    vegetation_path = root / VEGETATION
    if not _shape_ready(municipality_path) or not _shape_ready(vegetation_path):
        raise DataUnavailable('Malha municipal ou camada de vegetação local incompleta.')
    municipality_crs = _crs(municipality_path)
    vegetation_crs = _crs(vegetation_path)
    if municipality_crs.to_epsg() != 4674 or vegetation_crs.to_epsg() != 4674:
        raise DataUnavailable('As camadas precisam estar identificadas como SIRGAS 2000 (EPSG:4674).')
    if not _VEGETATION_SLOTS.acquire(blocking=False):
        raise BackendError('O processamento das camadas locais está ocupado; tente novamente em instantes.', status_code=429, code='local_data_busy')
    try:
        return _vegetation_cached(
            str(municipality_path), str(vegetation_path), ibge_id,
            tuple(_signature(municipality_path.with_suffix(ext)) for ext in ('.shp', '.shx', '.dbf', '.prj')),
            tuple(_signature(vegetation_path.with_suffix(ext)) for ext in ('.shp', '.shx', '.dbf', '.prj')),
        )
    except (OSError, ValueError, KeyError, shapefile.ShapefileException, UnicodeError, GEOSException) as exc:
        logger.exception('Não foi possível processar o recorte de vegetação')
        raise DataUnavailable('Não foi possível ler ou processar a camada local de vegetação.') from exc
    finally:
        _VEGETATION_SLOTS.release()


@lru_cache(maxsize=8)
def _vegetation_cached(municipality_path: str, vegetation_path: str, ibge_id: str, municipality_signature: tuple, vegetation_signature: tuple) -> dict[str, Any]:
    del municipality_signature, vegetation_signature
    with shapefile.Reader(municipality_path, encoding='utf-8', encodingErrors='strict') as reader:
        index = next((index for index, record in enumerate(reader.iterRecords()) if str(record['CD_MUN']).strip() == ibge_id), None)
        if index is None:
            raise DataUnavailable('Município não encontrado na malha local de 2025.')
        municipality = shape(reader.shape(index).__geo_interface__)
    if municipality.is_empty or not municipality.is_valid:
        raise DataUnavailable('A geometria municipal local está vazia ou inválida.')
    to_wgs84 = Transformer.from_crs(4674, 4326, always_xy=True).transform
    features = []
    total_bytes = 0
    skipped = 0
    truncated = False
    with shapefile.Reader(vegetation_path, encoding='utf-8', encodingErrors='strict') as reader:
        for item in reader.iterShapeRecords(bbox=municipality.bounds):
            geometry = shape(item.shape.__geo_interface__)
            if geometry.is_empty or not geometry.is_valid:
                skipped += 1
                continue
            if not geometry.intersects(municipality):
                continue
            clipped = geometry.intersection(municipality)
            if clipped.is_empty or clipped.geom_type not in ('Polygon', 'MultiPolygon'):
                continue
            simplified = clipped.simplify(0.0002, preserve_topology=True)
            feature = {
                'type': 'Feature',
                'geometry': mapping(transform(to_wgs84, simplified)),
                'properties': {'class': str(item.record['legenda'] or 'Classe não informada'), 'group': str(item.record['leg_sup'] or 'Não informado')},
            }
            feature_bytes = len(json.dumps(feature, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
            if len(features) >= MAX_FEATURES or total_bytes + feature_bytes > MAX_BYTES:
                truncated = True
                break
            features.append(feature)
            total_bytes += feature_bytes
    return {
        'type': 'FeatureCollection',
        'features': features,
        'metadata': {
            'source': 'Arquivo local vege_area.shp; instituição, ano, escala e licença não verificados.',
            'municipality_ibge_id': ibge_id,
            'simplification_degrees': 0.0002,
            'truncated': truncated,
            'skipped_invalid': skipped,
            'message': 'Camada simplificada apenas para visualização; inclui classes naturais e antrópicas. Não usar para calcular área ou ausência de vegetação.',
        },
    }


def soil_order(class_name: str, symbol: str) -> str:
    name = str(class_name or '').strip()
    if name:
        return name.split()[0]
    if re.sub(r'[^A-Za-z]', '', str(symbol or '')).upper() == 'AGUA':
        return 'Água'
    return 'Não informado'


def soil_geojson(root: Path, ibge_id: str) -> dict[str, Any]:
    municipality_path = root / MUNICIPALITIES
    soil_path = root / SOILS
    if not _shape_ready(municipality_path) or not _soil_ready(soil_path):
        raise DataUnavailable('Malha municipal ou camada local de solos incompleta.')
    if _crs(municipality_path).to_epsg() != 4674:
        raise DataUnavailable('A malha municipal precisa estar identificada como SIRGAS 2000 (EPSG:4674).')
    try:
        with shapefile.Reader(soil_path, encoding='latin1') as probe:
            minx, miny, maxx, maxy = probe.bbox
        if not (-180.0 <= minx < maxx <= 180.0 and -90.0 <= miny < maxy <= 90.0 and maxx - minx <= 60.0 and maxy - miny <= 60.0):
            raise DataUnavailable('As coordenadas da camada de solos não estão em graus geográficos compatíveis; o sistema de referência não pôde ser inferido.')
    except (OSError, shapefile.ShapefileException, ValueError) as exc:
        logger.exception('Não foi possível abrir a camada local de solos')
        raise DataUnavailable('Não foi possível ler a camada local de solos.') from exc
    if not _SOIL_SLOTS.acquire(blocking=False):
        raise BackendError('O processamento das camadas locais está ocupado; tente novamente em instantes.', status_code=429, code='local_data_busy')
    try:
        return _soil_cached(
            str(municipality_path), str(soil_path), ibge_id,
            tuple(_signature(municipality_path.with_suffix(ext)) for ext in ('.shp', '.shx', '.dbf', '.prj')),
            tuple(_signature(soil_path.with_suffix(ext)) for ext in ('.shp', '.shx', '.dbf')),
        )
    except (OSError, ValueError, KeyError, shapefile.ShapefileException, UnicodeError, GEOSException) as exc:
        logger.exception('Não foi possível processar o recorte de solos')
        raise DataUnavailable('Não foi possível ler ou processar a camada local de solos.') from exc
    finally:
        _SOIL_SLOTS.release()


@lru_cache(maxsize=8)
def _soil_cached(municipality_path: str, soil_path: str, ibge_id: str, municipality_signature: tuple, soil_signature: tuple) -> dict[str, Any]:
    del municipality_signature, soil_signature
    with shapefile.Reader(municipality_path, encoding='utf-8', encodingErrors='strict') as reader:
        index = next((index for index, record in enumerate(reader.iterRecords()) if str(record['CD_MUN']).strip() == ibge_id), None)
        if index is None:
            raise DataUnavailable('Município não encontrado na malha local de 2025.')
        municipality = shape(reader.shape(index).__geo_interface__)
    if municipality.is_empty or not municipality.is_valid:
        raise DataUnavailable('A geometria municipal local está vazia ou inválida.')
    to_wgs84 = Transformer.from_crs(4674, 4326, always_xy=True).transform
    to_equal_area = Transformer.from_crs(4674, 5880, always_xy=True).transform
    clipped_items = []
    skipped = 0
    with shapefile.Reader(soil_path, encoding='latin1', encodingErrors='strict') as reader:
        for item in reader.iterShapeRecords(bbox=municipality.bounds):
            geometry = shape(item.shape.__geo_interface__)
            if geometry.is_empty or not geometry.is_valid:
                skipped += 1
                continue
            if not geometry.intersects(municipality):
                continue
            clipped = geometry.intersection(municipality)
            if clipped.is_empty or clipped.geom_type not in ('Polygon', 'MultiPolygon') or clipped.area <= 0:
                continue
            clipped_items.append({
                'geometry': clipped,
                'area_m2': transform(to_equal_area, clipped).area,
                'order': soil_order(item.record['COMP11'], item.record['SIMBOLO']),
                'class': str(item.record['COMP11'] or '').strip() or ('Água' if soil_order('', item.record['SIMBOLO']) == 'Água' else 'Classe não informada'),
                'symbol': str(item.record['SIMBOLO'] or '').strip() or '—',
                'texture': str(item.record['TEXTURA'] or '').strip(),
            })
    total_area = sum(item['area_m2'] for item in clipped_items)
    orders: dict[str, dict[str, Any]] = {}
    for item in clipped_items:
        bucket = orders.setdefault(item['order'], {'area': 0.0, 'classes': {}})
        bucket['area'] += item['area_m2']
        bucket['classes'][item['class']] = bucket['classes'].get(item['class'], 0.0) + item['area_m2']
    composition = []
    for order, bucket in orders.items():
        dominant_class = max(bucket['classes'].items(), key=lambda pair: pair[1])[0]
        composition.append({
            'order': order,
            'share_percent': round(100 * bucket['area'] / total_area, 1) if total_area > 0 else None,
            'dominant_class': dominant_class,
        })
    composition.sort(key=lambda entry: -(entry['share_percent'] or 0))
    features = []
    total_bytes = 0
    truncated = False
    for item in clipped_items:
        simplified = item['geometry'].simplify(0.0002, preserve_topology=True)
        properties = {'class': item['class'], 'order': item['order'], 'symbol': item['symbol']}
        if item['texture']:
            properties['texture'] = item['texture']
        feature = {
            'type': 'Feature',
            'geometry': mapping(transform(to_wgs84, simplified)),
            'properties': properties,
        }
        feature_bytes = len(json.dumps(feature, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
        if len(features) >= MAX_FEATURES or total_bytes + feature_bytes > MAX_BYTES:
            truncated = True
            break
        features.append(feature)
        total_bytes += feature_bytes
    return {
        'type': 'FeatureCollection',
        'features': features,
        'metadata': {
            'source': 'Arquivo local "solos sbcs ibge.shp" (SIGEO/IBGE, classificação SBCS); ano, escala e licença não verificados.',
            'municipality_ibge_id': ibge_id,
            'simplification_degrees': 0.0002,
            'crs_inferred': True,
            'crs_note': 'O arquivo não possui .prj; as coordenadas em graus e a origem IBGE indicam SIRGAS 2000 (EPSG:4674), assumido para o recorte. A diferença frente a WGS 84 é desprezível nesta escala.',
            'composition': composition,
            'dominant_order': composition[0]['order'] if composition else None,
            'truncated': truncated,
            'skipped_invalid': skipped,
            'message': 'Solos simplificados para visualização; composição percentual aproximada por ordem de solo (SBCS) calculada sobre a área mapeada no recorte, podendo conter lacunas e generalizações da fonte. Não usar para projeto técnico, licenciamento ou medida de área oficial.',
        },
    }
