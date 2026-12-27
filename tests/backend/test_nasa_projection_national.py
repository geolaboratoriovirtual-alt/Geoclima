import json
from datetime import date

import numpy as np
import pytest
from scipy.io import netcdf_file

from backend.processing import nasa_projection as nasa
from backend.processing import prepare_nasa_projection_national as national


def monthly_grid(path, variable='tas', missing=False):
    with netcdf_file(path, 'w') as dataset:
        dataset.createDimension('time', 31)
        dataset.createDimension('lat', 1)
        dataset.createDimension('lon', 2)
        times = dataset.createVariable('time', 'f8', ('time',))
        times.units = 'days since 1850-01-01'
        times[:] = np.arange(31) + (date(2001, 1, 1) - date(1850, 1, 1)).days + 0.5
        dataset.createVariable('lat', 'f4', ('lat',))[:] = [-19.875]
        dataset.createVariable('lon', 'f4', ('lon',))[:] = [316.125, 316.875]
        data = dataset.createVariable(variable, 'f4', ('time', 'lat', 'lon'))
        data.units = 'K' if variable == 'tas' else 'kg m-2 s-1'
        data._FillValue = np.float32(1e20)
        data[:] = 293.15 if variable == 'tas' else 1 / 86400
        if missing:
            data[3, 0, 0] = data._FillValue
    return path.read_bytes()


def test_monthly_conversion_and_cell_selection(tmp_path):
    points = {'3106200': [-43.95, -19.92], '3136207': [-43.16, -19.84]}
    sums, latitudes, longitudes = national.extract_month(monthly_grid(tmp_path / 'tas.nc'), 'tas', 2001, 1, points)
    assert sums.tolist() == pytest.approx([620, 620], abs=0.01)
    assert latitudes.tolist() == [-19.875, -19.875]
    assert longitudes.tolist() == [-43.875, -43.125]
    sums, _, _ = national.extract_month(monthly_grid(tmp_path / 'pr.nc', 'pr'), 'pr', 2001, 1, points)
    assert sums.tolist() == pytest.approx([31, 31], abs=0.001)


def test_missing_and_distant_cells_are_not_filled(tmp_path):
    points = {'3106200': [-43.95, -19.92], '3136207': [-43.16, -19.84], '3550308': [-46.6, -23.5]}
    sums, _, _ = national.extract_month(monthly_grid(tmp_path / 'missing.nc', missing=True), 'tas', 2001, 1, points)
    assert np.isnan(sums[0])
    assert sums[1] == pytest.approx(620, abs=0.01)
    assert np.isnan(sums[2])
    with pytest.raises(ValueError, match='incompleta'):
        national.extract_month(monthly_grid(tmp_path / 'wrong.nc'), 'tas', 2001, 2, points)


def test_cache_rejects_modified_values(tmp_path):
    task = ('ACCESS-CM2', 'historical', 'tas', 1995, 1)
    path = national.cache_path(tmp_path, task)
    metadata = '{"method":"nasa-nex-national-1","points_sha256":"test","task":["ACCESS-CM2","historical","tas",1995,1],"values_sha256":"wrong"}'
    np.savez_compressed(path, metadata=metadata, sums=[1], latitudes=[2], longitudes=[3])
    with pytest.raises(ValueError, match='Integridade'):
        national.read_cache(path, task, 'test', 1)


def test_catalog_omits_incomplete_municipalities(tmp_path, monkeypatch):
    monkeypatch.setattr(national, 'MODELS', ('MODEL',))
    monkeypatch.setattr(national, 'EXPERIMENTS', {'historical': range(2001, 2002), 'ssp245': range(2002, 2003)})

    def read_record(path, task, digest, count):
        _, experiment, variable, year, month = task
        days = national.calendar.monthrange(year, month)[1]
        value = (20 if experiment == 'historical' else 22) * days if variable == 'tas' else days
        sums = np.array([value, value], dtype=float)
        if experiment == 'ssp245' and variable == 'pr' and month == 3:
            sums[1] = np.nan
        return {'metadata': {'params': {}, 'sha256_subset': 'abc', 'retrieved_at': '2026-01-01'}, 'sums': sums, 'latitudes': np.array([-19.875, -19.875]), 'longitudes': np.array([-43.875, -43.125])}

    monkeypatch.setattr(national, 'read_cache', read_record)
    result = national.create_catalog(tmp_path, {'3106200': [-43.95, -19.92], '3136207': [-43.16, -19.84]})
    assert result['unavailable'] == ['3136207']
    member = result['municipalities']['3106200']['members'][0]
    assert member['historical_temperature_c'] == 20
    assert member['projected_temperature_c'] == 22
    assert member['projected_precipitation_mm_year'] == 365


def test_national_catalog_is_preferred_only_when_available(tmp_path, monkeypatch):
    pilot = tmp_path / 'pilot.json'
    expanded = tmp_path / 'national.json'
    base = {'reference_period': '1995-2014', 'future_period': '2041-2060', 'scenario': 'SSP2-4.5', 'municipalities': {}, 'files': [{}] * 240}
    pilot.write_text(json.dumps({**base, 'methodology_version': 'nasa-nex-pilot-1'}))
    monkeypatch.setattr(nasa, 'CATALOG', pilot)
    monkeypatch.setattr(nasa, 'NATIONAL_CATALOG', expanded)
    nasa._catalog.cache_clear()
    try:
        assert nasa._catalog()['methodology_version'] == 'nasa-nex-pilot-1'
        expanded.write_text(json.dumps({**base, 'methodology_version': 'nasa-nex-national-1'}))
        nasa._catalog.cache_clear()
        assert nasa._catalog()['methodology_version'] == 'nasa-nex-national-1'
    finally:
        nasa._catalog.cache_clear()
