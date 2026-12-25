import math

import pytest

from backend.processing.climate_analog import rank_candidates


def test_rank_candidates_standardizes_and_excludes_selected_municipality():
    records = [
        {'ibge_id': '1000000', 'values': [10.0, 20.0, 100.0, 200.0]},
        {'ibge_id': '2000000', 'values': [11.0, 22.0, 110.0, 220.0]},
        {'ibge_id': '3000000', 'values': [12.0, 24.0, 120.0, 240.0]},
        {'ibge_id': '4000000', 'values': [13.0, 26.0, 130.0, 260.0]},
    ]
    ranked, scales = rank_candidates(records, [11.0, 22.0, 110.0, 220.0], '2000000')
    assert [item['ibge_id'] for item in ranked] == ['1000000', '3000000', '4000000']
    assert scales[1] == pytest.approx(scales[0] * 2)
    assert ranked[0]['distance'] == pytest.approx(1 / math.sqrt(1.25))
    assert ranked[1]['distance'] == pytest.approx(ranked[0]['distance'])
    assert ranked[2]['distance'] > ranked[1]['distance']


def test_rank_candidates_rejects_missing_or_constant_data():
    with pytest.raises(ValueError):
        rank_candidates([{'ibge_id': '1000000', 'values': [1, 1, 1, 1]}] * 3, [1, 1, 1, 1], '1000000')
    with pytest.raises(ValueError):
        rank_candidates([{'ibge_id': '1000000', 'values': [float('nan'), 1, 1, 1]}] * 3, [1, 1, 1, 1], '1000000')
