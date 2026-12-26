import argparse
import calendar
import csv
import hashlib
import io
import json
import math
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import numpy as np

from backend.processing.enso_pilot import _quarter, pilot_result
from backend.processing.prepare_enso_pilot import PILOTS, _write

BASE_URL = 'https://sws.cemaden.gov.br/PED/rest/'
DOCUMENTATION_URL = 'https://sws.cemaden.gov.br/PED/api/ui/'
STATION_PATTERN = re.compile(r'^[A-Za-z0-9]{3,30}$')


def _hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _request(client: httpx.Client, endpoint: str, params: dict) -> object:
    try:
        response = client.get(BASE_URL + endpoint, params=params)
    except httpx.RequestError as error:
        raise ValueError('Não foi possível conectar à API do Cemaden.') from error
    if response.status_code != 200:
        raise ValueError(f'Cemaden recusou a consulta ou está indisponível (HTTP {response.status_code}). Verifique o token e a documentação oficial.')
    try:
        return response.json()
    except ValueError as error:
        raise ValueError('Resposta do Cemaden não é JSON válido.') from error


def _pilot(code: str) -> None:
    if code not in PILOTS:
        raise ValueError('Esta etapa está limitada aos cinco municípios-piloto.')


def collect_stations(client: httpx.Client, root: Path, code: str) -> dict:
    _pilot(code)
    payload = _request(client, 'pcds-cadastro/dados-cadastrais', {'codibge': code, 'formato': 'JSON'})
    if not isinstance(payload, list):
        raise ValueError('Formato inesperado do cadastro de estações do Cemaden.')
    stations = []
    seen = set()
    for entry in payload:
        if not isinstance(entry, dict) or str(entry.get('codibge')) != code:
            raise ValueError('Cadastro contém estação de outro município ou registro inválido.')
        station = str(entry.get('codestacao', ''))
        if not STATION_PATTERN.fullmatch(station) or station in seen:
            raise ValueError('Código de estação inválido ou duplicado.')
        seen.add(station)
        stations.append({key: entry.get(key) for key in ('codestacao', 'nome', 'tipoestacao_descricao', 'latitude', 'longitude', 'data_instalacao', 'dh_inicio_inativo', 'dh_ultima_remessa')})
    result = {'schema_version': 1, 'ibge_id': code, 'source': DOCUMENTATION_URL, 'retrieved_at': _now(), 'stations': stations}
    _write(root / code / 'stations.json', result)
    return result


def collect_raw(client: httpx.Client, root: Path, code: str, station: str, start: date, end: date) -> dict:
    _pilot(code)
    if not STATION_PATTERN.fullmatch(station) or end <= start or (end - start).days > 31:
        raise ValueError('Informe estação válida e intervalo de até 31 dias, com fim posterior ao início.')
    catalog = json.loads((root / code / 'stations.json').read_text(encoding='utf-8'))
    if catalog.get('ibge_id') != code or not any(item.get('codestacao') == station for item in catalog.get('stations', [])):
        raise ValueError('Estação não consta no cadastro obtido para este município.')
    params = {'codibge': code, 'codestacao': station, 'rede': '11', 'sensor': '10', 'datainicio': start.strftime('%Y%m%d0000'), 'datafim': end.strftime('%Y%m%d0000')}
    payload = _request(client, 'pcds/pcds-dados-pg', params)
    rows = []
    page_hashes = set()
    for _ in range(1000):
        if not isinstance(payload, dict) or not isinstance(payload.get('data'), list):
            raise ValueError('Resposta paginada inválida; a coleta não foi salva.')
        data = payload['data']
        if not data:
            break
        if any(not isinstance(item, dict) or str(item.get('codestacao')) != station or str(item.get('id_sensor')) != '10' for item in data):
            raise ValueError('A resposta contém estação ou sensor diferente do solicitado.')
        fingerprint = _hash(json.dumps(data, sort_keys=True, ensure_ascii=False).encode('utf-8'))
        if fingerprint in page_hashes:
            raise ValueError('Página repetida; a coleta não foi salva.')
        page_hashes.add(fingerprint)
        rows.extend(data)
        scroll = payload.get('scroll')
        if not isinstance(scroll, str) or not scroll:
            raise ValueError('Paginação incompleta; a coleta não foi salva.')
        payload = _request(client, 'controle-paginacao/pagina', {'scroll': scroll})
    else:
        raise ValueError('Limite de páginas atingido; a coleta não foi salva.')
    result = {'schema_version': 1, 'ibge_id': code, 'station': station, 'sensor': 10, 'start': start.isoformat(), 'end': end.isoformat(), 'retrieved_at': _now(), 'source': DOCUMENTATION_URL, 'rows': rows}
    _write(root / code / 'raw' / f'{station}_{start.isoformat()}_{end.isoformat()}.json', result)
    return result


def load_reviewed_months(content: bytes, code: str, station: str) -> dict[str, float]:
    months = {}
    with io.StringIO(content.decode('utf-8-sig'), newline='') as stream:
        reader = csv.DictReader(stream)
        required = {'ibge_id', 'station', 'month', 'total_mm', 'valid_days', 'expected_days', 'quality_review'}
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)) or not required.issubset(reader.fieldnames):
            raise ValueError('CSV revisado sem as colunas obrigatórias.')
        for row in reader:
            if row['ibge_id'] != code or row['station'] != station:
                raise ValueError('Município ou estação no CSV difere da seleção.')
            month = row['month']
            if not isinstance(month, str) or not re.fullmatch(r'(19\d{2}|20\d{2})-(0[1-9]|1[0-2])', month) or month in months:
                raise ValueError('Mês inválido ou duplicado no CSV revisado.')
            year, month_number = map(int, month.split('-'))
            if not 1981 <= year <= 2024:
                raise ValueError('Mês fora do período do piloto.')
            days = calendar.monthrange(year, month_number)[1]
            try:
                total = float(row['total_mm'])
                valid = int(row['valid_days'])
                expected = int(row['expected_days'])
            except (TypeError, ValueError) as error:
                raise ValueError('Valores mensais inválidos no CSV revisado.') from error
            if row['quality_review'] != 'aceito' or valid != days or expected != days or not math.isfinite(total) or total < 0:
                raise ValueError('Inclua somente meses revisados e completos com total de chuva válido.')
            months[month] = total
    if not months:
        raise ValueError('CSV revisado sem meses válidos.')
    return months


def compare(root: Path, pilot_root: Path, code: str, station: str, csv_path: Path, reviewer: str, method: str) -> dict:
    _pilot(code)
    if not isinstance(reviewer, str) or not isinstance(method, str) or not STATION_PATTERN.fullmatch(station) or not reviewer.strip() or len(reviewer) > 120 or len(method.strip()) < 20 or len(method) > 1000:
        raise ValueError('Informe estação, responsável e metodologia de revisão (20 a 1000 caracteres).')
    catalog_path = root / code / 'stations.json'
    catalog_bytes = catalog_path.read_bytes()
    catalog = json.loads(catalog_bytes)
    entries = [item for item in catalog.get('stations', []) if item.get('codestacao') == station]
    if catalog.get('ibge_id') != code or len(entries) != 1:
        raise ValueError('Estação não encontrada no cadastro do município.')
    pilot = pilot_result(pilot_root, code)
    if pilot.get('status') != 'available':
        raise ValueError('Série e avaliação ENSO do município ainda não estão disponíveis ou não passaram na verificação de integridade.')
    series_path = pilot_root / code / 'series.json'
    evaluation_path = pilot_root / code / 'evaluation.json'
    series_bytes = series_path.read_bytes()
    evaluation_bytes = evaluation_path.read_bytes()
    oni_bytes = (pilot_root / 'oni.ascii.txt').read_bytes()
    if _hash(series_bytes) != pilot.get('series_sha256') or _hash(oni_bytes) != pilot.get('oni', {}).get('sha256') or json.loads(evaluation_bytes) != {key: value for key, value in pilot.items() if key != 'status'}:
        raise ValueError('Dados ENSO mudaram durante a leitura; repita a comparação.')
    series = json.loads(series_bytes)
    csv_bytes = csv_path.read_bytes()
    monthly = load_reviewed_months(csv_bytes, code, station)
    rows = []
    for hindcast in pilot['variables']['rainfall']['hindcasts']:
        year, season = hindcast['year'], hindcast['season']
        if not 2021 <= year <= 2024 or season not in ('JFM', 'AMJ', 'JAS', 'OND'):
            continue
        quarter = ('JFM', 'AMJ', 'JAS', 'OND').index(season)
        observed = _quarter(monthly, year, quarter, 'rainfall')
        chirps = _quarter(series['rainfall'], year, quarter, 'rainfall')
        if observed is None or chirps is None:
            continue
        predictions = hindcast['predictions']
        if not all(isinstance(predictions.get(model), (int, float)) and math.isfinite(predictions[model]) for model in ('A', 'B', 'C')):
            raise ValueError('Previsão retrospectiva inválida no piloto.')
        rows.append({'year': year, 'season': season, 'station_mm': observed, 'chirps_mm': chirps, 'models_mm': predictions})
    def metrics(values: list[float]) -> dict:
        if not values:
            return {'count': 0, 'mae': None, 'rmse': None}
        return {'count': len(values), 'mae': float(np.mean(np.abs(values))), 'rmse': float(np.sqrt(np.mean(np.square(values))))}
    comparisons = {'chirps': metrics([row['chirps_mm'] - row['station_mm'] for row in rows])}
    comparisons.update({model: metrics([row['models_mm'][model] - row['station_mm'] for row in rows]) for model in ('A', 'B', 'C')})
    csv_hash = _hash(csv_bytes)
    snapshot = root / code / 'reviewed' / f'{csv_hash}.csv'
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    temporary = snapshot.with_suffix(f'.{uuid4().hex}.tmp')
    temporary.write_bytes(csv_bytes)
    temporary.replace(snapshot)
    result = {'schema_version': 1, 'ibge_id': code, 'station': entries[0], 'source': DOCUMENTATION_URL, 'catalog_retrieved_at': catalog.get('retrieved_at'), 'generated_at': _now(), 'reviewer': reviewer.strip(), 'review_method': method.strip(), 'reviewed_months': len(monthly), 'reviewed_csv_sha256': csv_hash, 'catalog_sha256': _hash(catalog_bytes), 'pilot_series_sha256': _hash(series_bytes), 'pilot_evaluation_sha256': _hash(evaluation_bytes), 'oni_sha256': _hash(oni_bytes), 'period': '2021–2024', 'metrics': comparisons, 'quarters': rows}
    _write(root / code / 'comparison.json', result)
    return result


def result(root: Path, pilot_root: Path, code: str) -> dict:
    if code not in PILOTS:
        return {'status': 'outside_pilot', 'message': 'A comparação com o Cemaden está restrita aos cinco municípios-piloto.'}
    try:
        path = root / code / 'stations.json'
        catalog_bytes = path.read_bytes()
        catalog = json.loads(catalog_bytes)
        if catalog.get('schema_version') != 1 or catalog.get('ibge_id') != code or not isinstance(catalog.get('stations'), list):
            raise ValueError('Cadastro inválido.')
    except (OSError, ValueError, TypeError):
        return {'status': 'pending', 'message': 'Cadastro de estações ainda não consultado neste ambiente.'}
    output = {'status': 'stations_available', 'stations': catalog['stations'], 'catalog_retrieved_at': catalog.get('retrieved_at'), 'source': DOCUMENTATION_URL}
    try:
        comparison = json.loads((root / code / 'comparison.json').read_text(encoding='utf-8'))
        pilot = pilot_result(pilot_root, code)
        if comparison.get('schema_version') == 1 and comparison.get('ibge_id') == code and comparison.get('catalog_sha256') == _hash(catalog_bytes) and comparison.get('reviewed_csv_sha256') == _hash((root / code / 'reviewed' / f"{comparison.get('reviewed_csv_sha256', '')}.csv").read_bytes()) and comparison.get('pilot_series_sha256') == pilot.get('series_sha256') and comparison.get('pilot_evaluation_sha256') == _hash((pilot_root / code / 'evaluation.json').read_bytes()) and comparison.get('oni_sha256') == _hash((pilot_root / 'oni.ascii.txt').read_bytes()) and pilot.get('status') == 'available':
            output.update({'status': 'comparison_available', 'comparison': comparison})
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description='Pesquisa piloto de chuva observada pelo Cemaden.')
    parser.add_argument('--data-dir', type=Path, default=Path('data/processed/cemaden_pilot'))
    parser.add_argument('--pilot-dir', type=Path, default=Path('data/processed/enso_pilot'))
    sub = parser.add_subparsers(dest='command', required=True)
    stations = sub.add_parser('stations')
    stations.add_argument('--municipality', choices=list(PILOTS), required=True)
    raw = sub.add_parser('raw')
    raw.add_argument('--municipality', choices=list(PILOTS), required=True)
    raw.add_argument('--station', required=True)
    raw.add_argument('--start', type=date.fromisoformat, required=True)
    raw.add_argument('--end', type=date.fromisoformat, required=True)
    reviewed = sub.add_parser('compare')
    reviewed.add_argument('--municipality', choices=list(PILOTS), required=True)
    reviewed.add_argument('--station', required=True)
    reviewed.add_argument('--csv', type=Path, required=True)
    reviewed.add_argument('--reviewer', required=True)
    reviewed.add_argument('--method', required=True)
    args = parser.parse_args()
    if args.command == 'compare':
        output = compare(args.data_dir, args.pilot_dir, args.municipality, args.station, args.csv, args.reviewer, args.method)
        print(f"Comparação exploratória salva: {len(output['quarters'])} trimestres comuns.")
        return
    token = os.getenv('APP_CEMADEN_TOKEN', '').strip()
    if not token:
        parser.error('APP_CEMADEN_TOKEN não configurado no ambiente seguro do servidor.')
    try:
        with httpx.Client(headers={'token': token, 'Accept': 'application/json'}, timeout=30, follow_redirects=False) as client:
            if args.command == 'stations':
                output = collect_stations(client, args.data_dir, args.municipality)
                print(f"Cadastro obtido: {len(output['stations'])} estações.")
            else:
                output = collect_raw(client, args.data_dir, args.municipality, args.station, args.start, args.end)
                print(f"Coleta bruta salva: {len(output['rows'])} medições; revisão científica pendente.")
    except (OSError, ValueError) as error:
        parser.exit(1, f'Falha: {error}\n')


if __name__ == '__main__':
    main()
