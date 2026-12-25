import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.processing import prepare_risk_zones


class FakeCollection:
    schema = {'properties': {name: 'str' for name in ['cd_geocmu', 'data_setor', 'grau_risco', 'grau_vulne', 'orgao_exec', 'tipolo_g1', 'tipolo_g2', 'tipolo_g3', 'tipolo_g4', 'tipolo_g5']}}
    crs = SimpleNamespace(to_epsg=lambda: 4674)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def __len__(self):
        return 2

    def __iter__(self):
        yield {'properties': {'cd_geocmu': '3550308', 'data_setor': '2020-05-01T00:00:00', 'grau_risco': 'Alto', 'grau_vulne': 'Médio', 'orgao_exec': 'Órgão informado', 'tipolo_g1': 'Inundação', 'tipolo_g2': 'Inundação', 'tipolo_g3': 'Deslizamento', 'tipolo_g4': ' ', 'tipolo_g5': None}}
        yield {'properties': {'cd_geocmu': '3550308', 'data_setor': None, 'grau_risco': None, 'grau_vulne': None, 'orgao_exec': None, 'tipolo_g1': 'Inundação', 'tipolo_g2': None, 'tipolo_g3': None, 'tipolo_g4': None, 'tipolo_g5': None}}


def test_risk_preparation_and_api(tmp_path: Path, monkeypatch):
    monkeypatch.setitem(__import__('sys').modules, 'fiona', SimpleNamespace(open=lambda *args, **kwargs: FakeCollection()))
    source = tmp_path / 'risco.gdb'
    source.mkdir()
    (source / 'data').write_text('fixture')
    output = tmp_path / 'processed' / 'risco' / 'municipal_summary.json'
    metadata = prepare_risk_zones.prepare(source, output)
    assert metadata['source_sector_count'] == 2
    assert metadata['municipality_count'] == 1
    app = create_app(Settings(_env_file=None, database_url=None, scheduler_enabled=False, local_data_dir=tmp_path, processed_data_dir=tmp_path / 'processed'))
    with TestClient(app) as client:
        response = client.get('/api/v1/local-data/municipalities/3550308/risk')
        assert response.status_code == 200
        assert response.json()['source_status'] == 'unchanged'
        record = response.json()['record']
        assert record['sector_count'] == 2
        assert record['hazards'] == {'Inundação': 2, 'Deslizamento': 1}
        assert record['risk_grades'] == {'Alto': 1, 'Não informado': 1}
        assert record['earliest_date'] == record['latest_date'] == '2020-05-01'
        assert record['missing_dates'] == 1
        assert client.get('/api/v1/local-data/municipalities/3106200/risk').json()['record'] is None
        (source / 'data').write_text('fonte alterada')
        assert client.get('/api/v1/local-data/municipalities/3550308/risk').json()['source_status'] == 'changed'
        assert client.get('/api/v1/local-data/municipalities/not-valid/risk').status_code == 422


def test_risk_unavailable_does_not_imply_zero(tmp_path: Path):
    app = create_app(Settings(_env_file=None, database_url=None, scheduler_enabled=False, processed_data_dir=tmp_path))
    with TestClient(app) as client:
        assert client.get('/api/v1/local-data/municipalities/3106200/risk').status_code == 409
        output = tmp_path / 'risco' / 'municipal_summary.json'
        output.parent.mkdir()
        output.write_text(json.dumps({'schema_version': 99}))
        assert client.get('/api/v1/local-data/municipalities/3106200/risk').status_code == 409
