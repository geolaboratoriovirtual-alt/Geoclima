import math
from pathlib import Path

import pytest
from scipy.io import netcdf_file
from shapely.geometry import box

from backend.processing.compare_enso_sources import compare
from backend.processing.enso_pilot import _features, _metrics, _month_shift, _quarter, evaluate, parse_oni, pilot_result
from backend.processing.prepare_enso_pilot import _cells, _temperature


def synthetic_data():
    months = {}
    oni = {}
    for year in range(1980, 2026):
        for month in range(1, 13):
            months[f'{year:04d}-{month:02d}'] = 100 + 20 * math.sin(month * math.pi / 6) + (year - 1980) * .2
            oni[(year, month)] = (26 + math.sin(year / 2 + month / 6), math.sin(year / 2 + month / 6))
    return {'rainfall': months}, oni


def test_compare_local_netcdf_uses_center_month_and_does_not_overwrite(tmp_path):
    local_path = tmp_path / 'oni.nc'
    reference_path = tmp_path / 'oni.ascii.txt'
    with netcdf_file(str(local_path), 'w') as dataset:
        dataset.createDimension('time', 2)
        time = dataset.createVariable('time', 'f8', ('time',))
        time.units = 'days since 1950-1-1 00:00:0.0'
        time.calendar = 'standard'
        time[:] = [0, 31]
        value = dataset.createVariable('value', 'f4', ('time',))
        value[:] = [-1.53, -1.34]
    reference_path.write_text('SEAS YR TOTAL ANOM\nDJF 1950 25.0 -1.32\nJFM 1950 25.3 -1.34\n', encoding='ascii')
    original = local_path.read_bytes()
    report = compare(local_path, reference_path)
    assert report['common_records'] == 2
    assert report['different_records'] == 1
    assert report['maximum_absolute_difference_celsius'] == pytest.approx(.21)
    assert report['examples'][0]['center_month'] == '1950-01-01'
    assert local_path.read_bytes() == original


def test_oni_season_ends_in_correct_year_and_rejects_duplicates():
    content = 'SEAS YR TOTAL ANOM\nDJF 1999 26.2 -0.5\nNDJ 1999 27.0 0.8\n'
    assert parse_oni(content) == {(1999, 2): (26.2, -.5), (2000, 1): (27.0, .8)}
    with pytest.raises(ValueError):
        parse_oni(content + 'NDJ 1999 27.0 0.8\n')


def test_quarter_rejects_missing_values_without_replacing_with_zero():
    values = {'2020-01': 2, '2020-02': None, '2020-03': 4}
    assert _quarter(values, 2020, 0, 'rainfall') is None
    values['2020-02'] = 0
    assert _quarter(values, 2020, 0, 'rainfall') == 6
    assert _quarter(values, 2020, 0, 'temperature') == pytest.approx((2 * 31 + 4 * 31) / 91)


def test_features_exclude_oni_from_target_and_recent_local_quarter():
    values = {2020 * 4: 100, 2020 * 4 + 2: 200, 2020 * 4 + 3: 9999}
    oni = {(2020, 11): (26.0, 0.2), (2020, 8): (27.0, -0.1), (2021, 1): (40.0, 9.0)}
    result = _features(2021 * 4, values, oni)
    assert result is not None
    assert result[0][-2:] == [200, 100]
    assert result[1][5:8] == [0.2, -0.1, 26.0]
    assert _month_shift(2021, 1, -2) == (2020, 11)


def test_walk_forward_has_reserved_holdout_and_no_future_predictors():
    series, oni = synthetic_data()
    before = evaluate(series, oni, 'rainfall')
    changed_series = {'rainfall': dict(series['rainfall'])}
    for month in range(1, 13):
        changed_series['rainfall'][f'2021-{month:02d}'] += 1000
    changed_oni = dict(oni)
    for month in range(1, 13):
        changed_oni[(2021, month)] = (45, 10)
    after = evaluate(changed_series, changed_oni, 'rainfall')
    assert before['reports']['holdout']['models']['A']['count'] == 16
    original = next(row for row in before['hindcasts'] if row['year'] == 2021 and row['season'] == 'JFM')
    modified = next(row for row in after['hindcasts'] if row['year'] == 2021 and row['season'] == 'JFM')
    assert original['predictions'] == modified['predictions']
    assert original['observed'] != modified['observed']
    assert len(set(row['training_count'] for row in before['hindcasts'] if row['year'] >= 2022)) == 1


def test_zero_denominator_and_nonpilot_are_unavailable():
    rows = [{'observed': 0, 'predictions': {'A': 1}}]
    assert _metrics(rows, 'A', 'rainfall')['wape_percent'] is None
    assert pilot_result(Path('missing'), '3550308')['status'] == 'outside_pilot'


def test_spatial_cells_cover_polygon_without_overlap():
    geometry = box(-44.02, -20.02, -43.98, -19.98)
    cells = _cells(geometry)
    assert len(cells) == 1
    assert cells[0][:2] == (-20.0, -44.0)
    assert cells[0][2] > 0


def test_temperature_uses_nearest_unadjusted_grid_and_requires_complete_month(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {'latitude': -20.0, 'longitude': -44.0, 'daily_units': {'temperature_2m_mean': '°C'}, 'daily': {'time': [f'1981-01-{day:02d}' for day in range(1, 32)], 'temperature_2m_mean': [20.0] * 30 + [None]}}

    class Client:
        def get(self, url, params):
            assert params['models'] == 'era5_land'
            assert params['cell_selection'] == 'nearest'
            assert params['elevation'] == 'nan'
            return Response()

    monkeypatch.setattr('backend.processing.prepare_enso_pilot.time.sleep', lambda seconds: None)
    result = _temperature(Client(), box(-44.02, -20.02, -43.98, -19.98))
    assert result['months']['1981-01'] is None
    assert result['months']['1981-02'] is None


def test_api_reports_pending_and_rejects_invalid_identifier(client, tmp_path):
    client.app.state.settings.processed_data_dir = tmp_path
    assert client.get('/api/v1/climate/municipalities/3106200/enso-pilot').json()['status'] == 'pending'
    assert client.get('/api/v1/climate/municipalities/3550308/enso-pilot').json()['status'] == 'outside_pilot'
    assert client.get('/api/v1/climate/municipalities/invalid/enso-pilot').status_code == 422
