import argparse
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
POINTS = ROOT / 'backend' / 'data' / 'municipal_points_2025.json'
OUTPUT = ROOT / 'backend' / 'data' / 'disaster_atlas_1991_2025.json.gz'
SOURCE_URL = 'https://atlasdigital.mdr.gov.br/paginas/downloads.xhtml'
PROTOCOL = re.compile(r'^([A-Z]{2})-[A-Z]-(\d{7})-(\d{5})-(\d{8})$')
EXPECTED_HEADERS = ('Protocolo_S2iD', 'Nome_Municipio', 'Sigla_UF', 'regiao', 'Data_Registro', 'Data_Evento', 'Cod_Cobrade', 'tipologia', 'descricao_tipologia', 'grupo_de_desastre', 'Cod_IBGE_Mun', 'Setores Censitários', 'Status')


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def prepare(source: Path, output: Path = OUTPUT, points: Path = POINTS) -> dict:
    municipalities = json.loads(points.read_text(encoding='utf-8'))['points']
    workbook = load_workbook(source, read_only=True, data_only=True)
    try:
        sheet = workbook['Atlas Valores Originais']
        rows = sheet.iter_rows(max_col=len(EXPECTED_HEADERS), values_only=True)
        if tuple(next(rows)) != EXPECTED_HEADERS:
            raise ValueError('Cabeçalho da planilha do Atlas não corresponde à versão esperada.')
        candidates = []
        rejected = Counter()
        protocol_counts = Counter()
        source_rows = 0
        for row in rows:
            source_rows += 1
            protocol, name, state, region, registered, event, cobrade, category, description, group, code, sectors, status = row
            reasons = set()
            code = str(code)
            match = PROTOCOL.fullmatch(protocol) if isinstance(protocol, str) else None
            if not match:
                reasons.add('protocol_format')
            else:
                if match.group(2) != code or match.group(1) != state or match.group(3) != str(cobrade):
                    reasons.add('protocol_fields_mismatch')
                try:
                    datetime.strptime(match.group(4), '%Y%m%d')
                except ValueError:
                    reasons.add('invalid_protocol_date')
            if code not in municipalities:
                reasons.add('unknown_ibge_2025')
            if not isinstance(event, (date, datetime)) or not 1991 <= event.year <= 2025:
                reasons.add('invalid_event_date')
            if not isinstance(registered, (date, datetime)):
                reasons.add('invalid_registration_date')
            if status not in ('Registro', 'Reconhecido'):
                reasons.add('invalid_status')
            if not isinstance(description, str) or not description.strip() or not isinstance(group, str) or not group.strip():
                reasons.add('missing_type')
            if isinstance(protocol, str) and protocol:
                protocol_counts[protocol] += 1
            candidates.append((row, code, reasons))
        grouped = defaultdict(list)
        excluded_by_municipality = Counter()
        excluded = 0
        for row, code, reasons in candidates:
            protocol, name, state, region, registered, event, cobrade, category, description, group, _, sectors, status = row
            if protocol_counts[protocol] > 1:
                reasons.add('duplicate_protocol')
            if reasons:
                excluded += 1
                rejected.update(reasons)
                if code in municipalities:
                    excluded_by_municipality[code] += 1
                continue
            grouped[code].append([event.date().isoformat() if isinstance(event, datetime) else event.isoformat(), registered.date().isoformat() if isinstance(registered, datetime) else registered.isoformat(), str(cobrade), description, group, status, protocol])
        for records in grouped.values():
            records.sort(key=lambda item: (item[0], item[6]), reverse=True)
        catalog = {
            'version': 'atlas-1991-2025-v1.1',
            'source': 'Atlas Digital de Desastres no Brasil — MIDR/Defesa Civil',
            'source_url': SOURCE_URL,
            'source_file': source.name,
            'source_sha256': file_sha256(source),
            'source_sheet': 'Atlas Valores Originais',
            'period': '1991–2025',
            'source_rows': source_rows,
            'included_rows': source_rows - excluded,
            'excluded_rows': excluded,
            'exclusion_reasons': dict(sorted(rejected.items())),
            'excluded_by_municipality': dict(sorted(excluded_by_municipality.items())),
            'municipalities_with_records': len(grouped),
            'fields': ['event_date', 'registration_date', 'cobrade', 'type', 'group', 'status', 'protocol'],
            'municipalities': dict(sorted(grouped.items())),
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(catalog, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        with output.open('wb') as destination:
            with gzip.GzipFile(filename='', mode='wb', fileobj=destination, mtime=0) as compressed:
                compressed.write(payload)
        return {key: value for key, value in catalog.items() if key not in ('municipalities', 'excluded_by_municipality')}
    finally:
        workbook.close()


def main() -> None:
    parser = argparse.ArgumentParser(description='Prepara o catálogo municipal do Atlas Digital de Desastres.')
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.output), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
