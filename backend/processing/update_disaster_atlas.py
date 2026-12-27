import csv
import gzip
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import httpx
from openpyxl import Workbook

from backend.processing.prepare_disaster_atlas import EXPECTED_HEADERS, OUTPUT, file_sha256, prepare

RESOURCE_ID = '1c8aac93-f874-4f07-9405-86a0398dadd6'
METADATA_URL = 'https://dadosabertos.mdr.gov.br/api/3/action/resource_show'
CSV_URL = 'https://atlasdigital.mdr.gov.br/arquivos/2026/BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.csv'
MAX_BYTES = 150 * 1024 * 1024


def parse_date(value: str):
    try:
        return datetime.strptime(value, '%d/%m/%Y')
    except ValueError:
        return None


def download_source(path: Path) -> dict:
    with httpx.Client(timeout=httpx.Timeout(90, connect=30), follow_redirects=False) as client:
        response = client.get(METADATA_URL, params={'id': RESOURCE_ID})
        response.raise_for_status()
        metadata = response.json()
        if not metadata.get('success') or metadata['result'].get('id') != RESOURCE_ID:
            raise ValueError('Metadados oficiais do Atlas inválidos.')
        resource = metadata['result']
        if resource.get('format', '').upper() != 'CSV' or not resource.get('url', '').lower().endswith('/bd_atlas_1991_2025_v1.1_2026.08.06_consolidado.csv'):
            raise ValueError('O recurso oficial mudou; revisão manual necessária.')
        with client.stream('GET', CSV_URL) as response:
            response.raise_for_status()
            declared = response.headers.get('content-length')
            if declared and int(declared) > MAX_BYTES:
                raise ValueError('Arquivo oficial excede o limite permitido.')
            size = 0
            with path.open('wb') as destination:
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError('Arquivo oficial excede o limite permitido.')
                    destination.write(chunk)
            if not size or (declared and size != int(declared)):
                raise ValueError('Download do Atlas vazio ou incompleto.')
        return resource


def csv_to_workbook(source: Path, output: Path) -> None:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet('Atlas Valores Originais')
    try:
        with source.open('r', encoding='cp1252', newline='') as data:
            reader = csv.reader(data, delimiter=';', strict=True)
            headers = next(reader)
            if tuple(headers[:len(EXPECTED_HEADERS)]) != EXPECTED_HEADERS:
                raise ValueError('Cabeçalho CSV inesperado; revisão manual necessária.')
            sheet.append(EXPECTED_HEADERS)
            for line in reader:
                if len(line) != len(headers):
                    raise ValueError('Linha CSV incompleta ou com campos adicionais.')
                row = line[:len(EXPECTED_HEADERS)]
                row[4] = parse_date(row[4])
                row[5] = parse_date(row[5])
                if row[5] is not None and not 1991 <= row[5].year <= 2025:
                    raise ValueError('Período inesperado; revisão manual necessária.')
                sheet.append(row)
        workbook.save(output)
    except Exception:
        sheet.close()
        workbook.close()
        raise


def update(output: Path = OUTPUT) -> dict:
    with gzip.open(output, 'rt', encoding='utf-8') as stream:
        previous = json.load(stream)
    with tempfile.TemporaryDirectory() as directory:
        temporary = Path(directory)
        csv_path = temporary / 'atlas.csv'
        resource = download_source(csv_path)
        digest = file_sha256(csv_path)
        if previous.get('source_csv_sha256') == digest:
            return {'status': 'unchanged', 'source_sha256': digest}
        workbook_path = temporary / 'atlas.xlsx'
        candidate_path = temporary / 'candidate.json.gz'
        csv_to_workbook(csv_path, workbook_path)
        prepare(workbook_path, candidate_path)
        with gzip.open(candidate_path, 'rt', encoding='utf-8') as stream:
            candidate = json.load(stream)
        for key in ('source_rows', 'included_rows', 'municipalities_with_records'):
            if candidate[key] < previous[key] * 0.95:
                raise ValueError(f'Redução inesperada em {key}; catálogo anterior preservado.')
        if candidate['excluded_rows'] > max(previous['excluded_rows'] * 2, previous['excluded_rows'] + 500):
            raise ValueError('Aumento inesperado de registros retidos; catálogo anterior preservado.')
        candidate.update(source_file=CSV_URL.rsplit('/', 1)[-1], source_sha256=digest,
                         source_csv_sha256=digest, source_sheet=None,
                         source_resource_url=resource['url'], source_last_modified=resource.get('last_modified'))
        payload = json.dumps(candidate, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        staged = output.with_name(output.name + '.tmp')
        try:
            with staged.open('wb') as destination:
                with gzip.GzipFile(filename='', mode='wb', fileobj=destination, mtime=0) as compressed:
                    compressed.write(payload)
            os.replace(staged, output)
        finally:
            staged.unlink(missing_ok=True)
        return {'status': 'updated', 'source_sha256': digest, 'source_rows': candidate['source_rows'],
                'included_rows': candidate['included_rows'], 'excluded_rows': candidate['excluded_rows']}


if __name__ == '__main__':
    print(json.dumps(update(), ensure_ascii=False, indent=2))
