import csv
import gzip
import json

import pytest
from openpyxl import load_workbook

from backend.processing import update_disaster_atlas as updater
from backend.processing.prepare_disaster_atlas import EXPECTED_HEADERS


def test_csv_converter_preserves_fields_and_dates(tmp_path):
    source = tmp_path / 'source.csv'
    workbook_path = tmp_path / 'source.xlsx'
    with source.open('w', encoding='cp1252', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow([*EXPECTED_HEADERS, 'extra'])
        writer.writerow(['MG-F-3136207-12200-20200102', 'João Monlevade', 'MG', 'Sudeste', '03/01/2020', '02/01/2020', '12200', '1', 'Enxurradas', 'Hidrológico', '3136207', '', 'Registro', ''])
    updater.csv_to_workbook(source, workbook_path)
    workbook = load_workbook(workbook_path, read_only=True)
    try:
        rows = list(workbook['Atlas Valores Originais'].values)
        assert rows[1][1] == 'João Monlevade'
        assert rows[1][5].date().isoformat() == '2020-01-02'
        assert rows[1][10] == '3136207'
    finally:
        workbook.close()


def test_csv_converter_rejects_unexpected_period_and_truncated_rows(tmp_path):
    source = tmp_path / 'source.csv'
    with source.open('w', encoding='cp1252', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(EXPECTED_HEADERS)
        writer.writerow(['p', 'n', 'MG', 'r', '01/01/2026', '01/01/2026', '1', '1', 't', 'g', '3136207', '', 'Registro'])
    with pytest.raises(ValueError, match='Período inesperado'):
        updater.csv_to_workbook(source, tmp_path / 'out.xlsx')
    with source.open('w', encoding='cp1252', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(EXPECTED_HEADERS)
        writer.writerow(['truncated'])
    with pytest.raises(ValueError, match='Linha CSV incompleta'):
        updater.csv_to_workbook(source, tmp_path / 'out.xlsx')


def test_failed_candidate_keeps_previous_catalog(tmp_path, monkeypatch):
    output = tmp_path / 'atlas.json.gz'
    previous = {'source_rows': 100, 'included_rows': 98, 'excluded_rows': 2, 'municipalities_with_records': 50}
    with gzip.open(output, 'wt', encoding='utf-8') as stream:
        json.dump(previous, stream)
    original = output.read_bytes()
    def download(path):
        path.write_bytes(b'new csv')
        return {'url': 'https://example.org/atlas.csv'}
    def prepare(source, candidate):
        with gzip.open(candidate, 'wt', encoding='utf-8') as stream:
            json.dump({**previous, 'source_rows': 10}, stream)
    monkeypatch.setattr(updater, 'download_source', download)
    monkeypatch.setattr(updater, 'csv_to_workbook', lambda source, output: None)
    monkeypatch.setattr(updater, 'prepare', prepare)
    with pytest.raises(ValueError, match='Redução inesperada'):
        updater.update(output)
    assert output.read_bytes() == original
