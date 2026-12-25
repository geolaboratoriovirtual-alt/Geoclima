import math

import pytest

from backend.indicators.composite import composite_index, deterministic_sensitivity_analysis
from backend.indicators.normalization import min_max_normalize


def test_min_max_preserves_missing_and_normalizes_observed_values():
    assert min_max_normalize([0, 5, 10, None]) == [0.0, 0.5, 1.0, None]


def test_min_max_can_reverse_direction_and_clip_explicit_bounds():
    assert min_max_normalize([2, 8, 12], higher_is_risk=False, minimum=0, maximum=10) == pytest.approx([
        0.8,
        0.2,
        0.0,
    ])


def test_min_max_constant_series_is_undefined_not_zero():
    assert min_max_normalize([4, 4, None]) == [None, None, None]
    assert min_max_normalize([None, None]) == [None, None]


def test_min_max_rejects_nan_and_invalid_bounds():
    with pytest.raises(ValueError):
        min_max_normalize([1, math.nan])
    with pytest.raises(ValueError):
        min_max_normalize([1], minimum=2, maximum=1)


def test_composite_is_transparent_and_complements_adaptive_capacity():
    result = composite_index(threat=0.2, exposure=0.4, sensitivity=0.6, adaptive_capacity=0.8)
    assert result.score == pytest.approx(0.35)
    assert result.contributions == {
        "threat": pytest.approx(0.05),
        "exposure": pytest.approx(0.10),
        "sensitivity": pytest.approx(0.15),
        "adaptive_capacity": pytest.approx(0.05),
    }
    assert result.missing_dimensions == ()


def test_composite_does_not_turn_missing_dimension_into_zero():
    result = composite_index(threat=0.2, exposure=0.4, sensitivity=0.6, adaptive_capacity=None)
    assert result.score is None
    assert result.contributions["adaptive_capacity"] is None
    assert result.missing_dimensions == ("adaptive_capacity",)


def test_composite_normalizes_custom_weights_and_validates_ranges():
    result = composite_index(
        threat=1,
        exposure=0,
        sensitivity=0,
        adaptive_capacity=1,
        weights={"threat": 2, "exposure": 1, "sensitivity": 1, "adaptive_capacity": 0},
    )
    assert result.score == pytest.approx(0.5)
    assert sum(result.weights.values()) == pytest.approx(1)
    with pytest.raises(ValueError):
        composite_index(threat=2, exposure=0, sensitivity=0, adaptive_capacity=0)


def test_sensitivity_analysis_is_deterministic_and_keeps_missing_scores():
    dimensions = {"threat": 0.8, "exposure": 0.4, "sensitivity": 0.5, "adaptive_capacity": 0.7}
    first = deterministic_sensitivity_analysis(dimensions)
    second = deterministic_sensitivity_analysis(dimensions)
    assert first == second
    assert len(first) == 9
    assert all(sum(item["weights"].values()) == pytest.approx(1) for item in first)
    missing = dict(dimensions, threat=None)
    assert all(item["score"] is None for item in deterministic_sensitivity_analysis(missing))
