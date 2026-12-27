import json
from datetime import datetime

from openpyxl import Workbook

from backend.processing import disaster_atlas
from backend.processing.prepare_disaster_atlas import EXPECTED_HEADERS, prepare


def test_import_validates_protocols_dates_codes_status_and_duplicates(tmp_path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Atlas Valores Originais'
    sheet.append(EXPECTED_HEADERS)
    def row(protocol, code=3136207, event=datetime(2020, 1, 2), status='Registro', cobrade=12200):
        return [protocol, 'João Monlevade', 'MG', 'Sudeste', datetime(2020, 1, 3), event, cobrade, 1, 'Enxurradas', 'Hidrológico', code, '', status]
    valid = 'MG-F-3136207-12200-20200102'
    duplicate = 'MG-F-3136207-12200-20200104'
    for record in [row(valid), row('invalid'), row('MG-F-3136207-12200-20201301'), row('MG-F-3136207-14110-20200102'), row('MG-F-3136207-12200-20200103', code=9999999), row('MG-F-3136207-12200-20200105', event=datetime(2026, 1, 1)), row('MG-F-3136207-12200-20200106', status='Outro'), row(duplicate), row(duplicate)]:
        sheet.append(record)
    source = tmp_path / 'atlas.xlsx'
    workbook.save(source)
    points = tmp_path / 'points.json'
    points.write_text(json.dumps({'points': {'3136207': [0, 0]}}), encoding='utf-8')
    output = tmp_path / 'atlas.json.gz'
    result = prepare(source, output, points)
    assert result['source_rows'] == 9
    assert result['included_rows'] == 1
    assert result['excluded_rows'] == 8
    assert result['exclusion_reasons']['duplicate_protocol'] == 2
    assert result['exclusion_reasons']['invalid_protocol_date'] == 1
    assert result['exclusion_reasons']['invalid_status'] == 1
    assert result['exclusion_reasons']['invalid_event_date'] == 1
    assert result['exclusion_reasons']['unknown_ibge_2025'] == 1


def test_api_filters_period_type_and_paginates(client, monkeypatch):
    records = [
        ['2021-01-03', '2021-01-04', '12200', 'Enxurradas', 'Hidrológico', 'Reconhecido', 'protocol-1'],
        ['2020-03-02', '2020-03-03', '14110', 'Estiagem e Seca', 'Climatológico', 'Registro', 'protocol-2'],
        ['2020-01-02', '2020-01-03', '12200', 'Enxurradas', 'Hidrológico', 'Registro', 'protocol-3'],
    ]
    catalog = {'source': 'Atlas', 'source_url': 'https://example.org', 'period': '1991–2025', 'version': 'test', 'source_rows': 3, 'included_rows': 3, 'excluded_rows': 0, 'municipalities_with_records': 1, 'excluded_by_municipality': {'3136207': 1}, 'municipalities': {'3136207': records}}
    monkeypatch.setattr(disaster_atlas, '_catalog', lambda: catalog)
    monkeypatch.setattr(disaster_atlas, '_municipalities', lambda: {'3136207': [], '3106200': []})
    endpoint = '/api/v1/climate/municipalities/3136207/disasters'
    result = client.get(endpoint, params={'start_year': 2020, 'end_year': 2020, 'disaster_type': 'Enxurradas'}).json()
    assert result['total'] == 1
    assert result['excluded_for_ibge_code'] == 1
    assert result['items'][0]['protocol'] == 'protocol-3'
    assert result['items'][0]['status'] == 'Registro'
    assert result['types'] == ['Enxurradas', 'Estiagem e Seca']
    second_page = client.get(endpoint, params={'page': 2, 'page_size': 1}).json()
    assert second_page['total'] == 3
    assert second_page['items'][0]['protocol'] == 'protocol-2'
    assert client.get(endpoint, params={'start_year': 2022, 'end_year': 2020}).status_code == 422
    assert client.get(endpoint, params={'page_size': 101}).status_code == 422
    assert client.get('/api/v1/climate/municipalities/9999999/disasters').status_code == 404
    assert client.get('/api/v1/climate/municipalities/3106200/disasters').json()['total'] == 0


def test_installed_atlas_catalog_and_joao_monlevade(client):
    summary = client.get('/api/v1/climate/disasters/summary')
    assert summary.status_code == 200
    result = summary.json()
    assert result['source_rows'] > 0
    assert result['included_rows'] + result['excluded_rows'] == result['source_rows']
    response = client.get('/api/v1/climate/municipalities/3136207/disasters')
    assert response.status_code == 200
    assert response.json()['total'] > 0
    assert all(row['status'] in ('Registro', 'Reconhecido') for row in response.json()['items'])
