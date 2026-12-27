from datetime import date

import numpy as np
import pytest
from scipy.io import netcdf_file

from backend.processing import nasa_projection as nasa
from backend.processing import prepare_nasa_projection_pilot as prepare


def sample_grid(path, variable='tas', value=293.15, year=2001, missing=False):
    with netcdf_file(path, 'w') as dataset:
        dataset.createDimension('time', 365)
        dataset.createDimension('lat', 1)
        dataset.createDimension('lon', 2)
        times = dataset.createVariable('time', 'f8', ('time',))
        times.units = 'days since 1850-01-01'
        times[:] = np.arange(365) + (date(year, 1, 1) - date(1850, 1, 1)).days + 0.5
        latitudes = dataset.createVariable('lat', 'f4', ('lat',))
        latitudes[:] = [-19.875]
        longitudes = dataset.createVariable('lon', 'f4', ('lon',))
        longitudes[:] = [316.125, 316.875]
        data = dataset.createVariable(variable, 'f4', ('time', 'lat', 'lon'))
        data.units = 'K' if variable == 'tas' else 'kg m-2 s-1'
        data._FillValue = np.float32(1e20)
        data[:] = value
        if missing:
            data[3, 0, 0] = data._FillValue
    return path.read_bytes()


def test_daily_conversion_and_nearest_cell(tmp_path):
    points = {'3106200': [-43.95, -19.92], '3136207': [-43.16, -19.84]}
    temperature = prepare.extract_values(sample_grid(tmp_path / 'tas.nc'), 'tas', 2001, points)
    assert temperature['3106200']['annual'] == pytest.approx(20, abs=0.001)
    assert temperature['3106200']['cell_longitude'] == -43.875
    assert temperature['3136207']['cell_longitude'] == -43.125
    rain = prepare.extract_values(sample_grid(tmp_path / 'pr.nc', 'pr', 1 / 86400), 'pr', 2001, points)
    assert rain['3136207']['annual'] == pytest.approx(365, abs=0.001)


def test_missing_or_incomplete_daily_series_is_rejected(tmp_path):
    points = {'3106200': [-43.95, -19.92]}
    with pytest.raises(ValueError, match='ausentes'):
        prepare.extract_values(sample_grid(tmp_path / 'missing.nc', missing=True), 'tas', 2001, points)
    with pytest.raises(ValueError, match='incompleta'):
        prepare.extract_values(sample_grid(tmp_path / 'wrong_year.nc'), 'tas', 2002, points)


def test_catalog_rejects_partial_collection():
    with pytest.raises(ValueError, match='incompleta'):
        prepare.build_catalog([], {'3106200': [-43.95, -19.92]})


def test_nasa_endpoint_preserves_model_specific_baselines(client, monkeypatch):
    members = [
        {'model': model, 'historical_temperature_c': 20 + index, 'projected_temperature_c': 22 + index, 'historical_precipitation_mm_year': 1000 + 100 * index, 'projected_precipitation_mm_year': 1200 + 100 * index, 'cell_longitude': -43.875, 'cell_latitude': -19.875}
        for index, model in enumerate(sorted(nasa.EXPECTED_MODELS))
    ]
    data = {'source': 'NASA NEX-GDDP-CMIP6 v2.0', 'source_url': 'https://registry.opendata.aws/nex-gddp-cmip6/', 'reference_period': '1995-2014', 'future_period': '2041-2060', 'scenario': 'SSP2-4.5', 'resolution': '0,25 grau', 'methodology_version': 'nasa-nex-pilot-1', 'generated_at': '2026-12-26T00:00:00+00:00', 'files': [], 'municipalities': {'3106200': {'point_latitude': -19.92, 'point_longitude': -43.95, 'members': members}}}
    monkeypatch.setattr(nasa, '_catalog', lambda: data)
    response = client.get('/api/v1/climate/municipalities/3106200/nasa-projection')
    assert response.status_code == 200
    result = response.json()
    assert result['average']['historical_temperature_c'] == 21
    assert result['average']['projected_temperature_c'] == 23
    assert result['average']['temperature_change_c'] == 2
    assert all(member['precipitation_change_mm_year'] == 200 for member in result['members'])
    assert 'não observações' in result['notice']
    assert client.get('/api/v1/climate/municipalities/3550308/nasa-projection').status_code == 404
    assert client.get('/api/v1/climate/municipalities/invalid/nasa-projection').status_code == 422
    members[0]['historical_temperature_c'] = float('nan')
    assert client.get('/api/v1/climate/municipalities/3106200/nasa-projection').status_code == 409
