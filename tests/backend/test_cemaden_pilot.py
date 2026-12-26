import hashlib
import json
from datetime import date

import httpx
import pytest

from backend.processing import cemaden_pilot
from backend.processing.prepare_enso_pilot import _write

CODE = '3106200'
STATION = '310620001A'


def test_catalog_and_pagination_are_limited_to_selected_station(tmp_path):
    requests = []
    def handler(request):
        requests.append(request)
        assert request.headers['token'] == 'fake'
        if request.url.path.endswith('/dados-cadastrais'):
            return httpx.Response(200, json=[{'codibge': int(CODE), 'codestacao': STATION, 'nome': 'Estação de teste', 'tipoestacao_descricao': 'Pluviométrica'}])
        if request.url.path.endswith('/pcds-dados-pg'):
            return httpx.Response(200, json={'data': [{'codestacao': STATION, 'id_sensor': 10, 'valor': 0}], 'scroll': 'pagina'})
        return httpx.Response(200, json={'data': [], 'scroll': None})
    with httpx.Client(transport=httpx.MockTransport(handler), headers={'token': 'fake'}) as client:
        stations = cemaden_pilot.collect_stations(client, tmp_path, CODE)
        raw = cemaden_pilot.collect_raw(client, tmp_path, CODE, STATION, date(2021, 1, 1), date(2021, 2, 1))
        assert stations['stations'][0]['codestacao'] == STATION
        assert raw['rows'][0]['valor'] == 0
        assert len(requests) == 3
        with pytest.raises(ValueError, match='até 31 dias'):
            cemaden_pilot.collect_raw(client, tmp_path, CODE, STATION, date(2021, 1, 1), date(2021, 3, 1))
        with pytest.raises(ValueError, match='não consta'):
            cemaden_pilot.collect_raw(client, tmp_path, CODE, 'outra', date(2021, 1, 1), date(2021, 2, 1))


def test_repeated_or_unexpected_pages_do_not_save_partial_data(tmp_path):
    _write(tmp_path / CODE / 'stations.json', {'ibge_id': CODE, 'stations': [{'codestacao': STATION}]})
    page = {'data': [{'codestacao': STATION, 'id_sensor': 10}], 'scroll': 'pagina'}
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=page)), headers={'token': 'fake'}) as client:
        with pytest.raises(ValueError, match='Página repetida'):
            cemaden_pilot.collect_raw(client, tmp_path, CODE, STATION, date(2021, 1, 1), date(2021, 2, 1))
    assert not (tmp_path / CODE / 'raw').exists()


def prepare_pilot(root):
    root.mkdir(parents=True)
    oni = b'official-placeholder'
    (root / 'oni.ascii.txt').write_bytes(oni)
    _write(root / CODE / 'series.json', {'ibge_id': CODE, 'rainfall': {'2021-01': 110, '2021-02': 110, '2021-03': 110}})
    series = (root / CODE / 'series.json').read_bytes()
    _write(root / CODE / 'evaluation.json', {'schema_version': 1, 'ibge_id': CODE, 'series_sha256': hashlib.sha256(series).hexdigest(), 'oni': {'sha256': hashlib.sha256(oni).hexdigest()}, 'variables': {'rainfall': {'hindcasts': [{'year': 2021, 'season': 'JFM', 'predictions': {'A': 290, 'B': 300, 'C': 310}}]}}})


def test_reviewed_complete_quarter_and_integrity(tmp_path):
    root, pilot = tmp_path / 'cemaden', tmp_path / 'enso'
    prepare_pilot(pilot)
    _write(root / CODE / 'stations.json', {'schema_version': 1, 'ibge_id': CODE, 'retrieved_at': '2024-01-01', 'stations': [{'codestacao': STATION}]})
    csv = tmp_path / 'review.csv'
    csv.write_text('ibge_id,station,month,total_mm,valid_days,expected_days,quality_review\n3106200,310620001A,2021-01,100,31,31,aceito\n3106200,310620001A,2021-02,100,28,28,aceito\n3106200,310620001A,2021-03,100,31,31,aceito\n', encoding='utf-8')
    output = cemaden_pilot.compare(root, pilot, CODE, STATION, csv, 'Revisor de teste', 'Revisão de cobertura e qualidade da estação')
    assert output['metrics']['chirps']['mae'] == 30
    assert output['metrics']['A']['rmse'] == 10
    assert output['metrics']['B']['mae'] == 0
    assert output['metrics']['C']['count'] == 1
    assert cemaden_pilot.result(root, pilot, CODE)['status'] == 'comparison_available'
    snapshot = root / CODE / 'reviewed' / f"{output['reviewed_csv_sha256']}.csv"
    snapshot.write_text('alterado', encoding='utf-8')
    assert cemaden_pilot.result(root, pilot, CODE)['status'] == 'stations_available'


def test_review_rejects_incomplete_and_wrong_station():
    header = 'ibge_id,station,month,total_mm,valid_days,expected_days,quality_review\n'
    with pytest.raises(ValueError, match='completos'):
        cemaden_pilot.load_reviewed_months((header + f'{CODE},{STATION},2021-02,0,27,28,aceito\n').encode(), CODE, STATION)
    with pytest.raises(ValueError, match='difere'):
        cemaden_pilot.load_reviewed_months((header + f'{CODE},outra,2021-02,0,28,28,aceito\n').encode(), CODE, STATION)
    assert cemaden_pilot.load_reviewed_months((header + f'{CODE},{STATION},2021-02,0,28,28,aceito\n').encode(), CODE, STATION) == {'2021-02': 0.0}


def test_public_endpoint_never_requires_token(client, tmp_path):
    client.app.state.settings.processed_data_dir = tmp_path
    assert client.get(f'/api/v1/climate/municipalities/{CODE}/cemaden-pilot').json()['status'] == 'pending'
    assert client.get('/api/v1/climate/municipalities/3550308/cemaden-pilot').json()['status'] == 'outside_pilot'
    assert client.get('/api/v1/climate/municipalities/invalid/cemaden-pilot').status_code == 422
