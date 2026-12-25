import pytest

from backend.processing.sbn import SBN_CAVEAT, SbnCriteria, screen_sbn
from backend.spatial_analysis.moran import benjamini_hochberg


def test_sbn_screening_explains_every_trigger_and_does_not_replace_studies():
    criteria = SbnCriteria(
        flood_events_10y=3,
        urban_imperviousness_percent=60,
        riparian_deforestation_percent=30,
    )
    opportunities = screen_sbn(criteria)
    assert {item.intervention_type for item in opportunities} == {
        "riparian_restoration",
        "urban_sponging",
    }
    assert opportunities[0].score >= opportunities[1].score
    for opportunity in opportunities:
        assert len(opportunity.matched_criteria) == 2
        assert all("observed_value" in match and "threshold" in match for match in opportunity.matched_criteria)
        assert opportunity.caveat == SBN_CAVEAT
        assert opportunity.to_dict()["screening_only"] is True


def test_sbn_missing_criterion_means_no_opportunity_instead_of_imputation():
    assert screen_sbn(SbnCriteria(flood_events_10y=10)) == []
    assert screen_sbn(SbnCriteria(flood_events_10y=3, urban_imperviousness_percent=20)) == []


def test_sbn_rejects_negative_non_finite_and_invalid_percentage_observations():
    with pytest.raises(ValueError):
        screen_sbn(SbnCriteria(flood_events_10y=-1))
    with pytest.raises(ValueError):
        screen_sbn(SbnCriteria(flood_events_10y=float("nan")))
    with pytest.raises(ValueError):
        screen_sbn(SbnCriteria(urban_imperviousness_percent=101))


def test_benjamini_hochberg_preserves_missing_and_controls_rejections():
    result = benjamini_hochberg([0.01, 0.02, 0.03, None], alpha=0.05)
    assert result.adjusted_p_values == (pytest.approx(0.03), pytest.approx(0.03), pytest.approx(0.03), None)
    assert result.significant == (True, True, True, None)


def test_benjamini_hochberg_validates_probabilities():
    with pytest.raises(ValueError):
        benjamini_hochberg([1.2])
