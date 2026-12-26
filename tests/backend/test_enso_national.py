import hashlib
import json

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from backend.processing import enso_national


def raster_file(path, values):
    with rasterio.open(path, 'w', driver='GTiff', width=2, height=1, count=1, dtype='float32', crs='EPSG:4326', transform=from_origin(-44, -20, .1, .1), nodata=-9999) as dataset:
        dataset.write(np.asarray([values], dtype='float32'), 1)


def test_zonal_mean_uses_area_and_does_not_fill_missing_cells(tmp_path):
    path = tmp_path / 'monthly.tif'
    geometry = box(-44, -20.1, -43.8, -20)
    raster_file(path, [0, 10])
    assert enso_national.zonal_mean(path, geometry, 'rainfall') == pytest.approx(5, abs=.01)
    raster_file(path, [0, -9999])
    assert enso_national.zonal_mean(path, geometry, 'rainfall') is None
    assert enso_national.zonal_mean(path, box(-44.1, -20.1, -43.8, -20), 'rainfall') is None


def test_batch_integrity_resume_and_missing_values(tmp_path, monkeypatch):
    root, pilot = tmp_path / 'national', tmp_path / 'pilot'
    pilot.mkdir()
    oni = 'SEAS YR TOTAL ANOM\n' + ''.join(f'{season} {year} 26.0 0.2\n' for year in range(1980, 2025) for season in ('DJF', 'JFM', 'FMA', 'MAM', 'AMJ', 'MJJ', 'JJA', 'JAS', 'ASO', 'SON', 'OND', 'NDJ'))
    (pilot / 'oni.ascii.txt').write_bytes(oni.encode('ascii'))
    (pilot / 'oni_metadata.json').write_text(json.dumps({'sha256': hashlib.sha256(oni.encode('ascii')).hexdigest()}), encoding='utf-8')
    raster = tmp_path / 'input.tif'
    raster_file(raster, [1, 2])
    source = {'name': 'Fonte de teste', 'url': 'https://example.org/', 'version': 'teste', 'retrieved_at': '2024-01-01'}
    manifest = {'schema_version': 1, 'sources': {'rainfall': {**source, 'unit': 'mm/month'}, 'temperature': {**source, 'unit': 'degC'}}, 'rasters': [{'variable': 'rainfall', 'month': f'{year}-{month:02}', 'path': raster.name, 'sha256': enso_national._hash(raster)} for year in range(1981, 2025) for month in range(1, 13)]}
    manifest_path = tmp_path / 'manifest.json'
    manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    monkeypatch.setattr(enso_national, 'municipal_catalog', lambda root: [{'ibge_id': '3550308', 'municipality': 'São Paulo', 'state': 'SP', 'region': 'Sudeste', 'geometry': box(-44, -20.1, -43.8, -20)}])
    calls = []
    monkeypatch.setattr(enso_national, 'zonal_mean', lambda path, geometry, variable: calls.append(variable) or 3.0)
    enso_national.process(root, pilot, manifest_path, tmp_path, 0, 1)
    result = enso_national.national_result(root, pilot, '3550308')
    assert result['status'] == 'available'
    assert result['variables']['rainfall']['reports']['holdout']['models']['A']['count'] == 16
    assert result['variables']['temperature']['reports']['holdout']['models']['A']['mae'] is None
    enso_national.process(root, pilot, manifest_path, tmp_path, 0, 1)
    assert len(calls) == 528
    (root / '3550308' / 'series.json').write_text('{}', encoding='utf-8')
    assert enso_national.national_result(root, pilot, '3550308')['status'] == 'pending'
    raster.write_bytes(b'alterado')
    with pytest.raises(ValueError, match='Hash divergente'):
        enso_national.load_manifest(manifest_path)


def test_national_endpoint_reports_unprocessed_municipalities(client, tmp_path):
    client.app.state.settings.processed_data_dir = tmp_path
    assert client.get('/api/v1/climate/municipalities/3550308/enso').json()['status'] == 'pending'
    assert client.get('/api/v1/climate/municipalities/invalid/enso').status_code == 422
