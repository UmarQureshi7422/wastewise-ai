import pytest
from backend.cost_estimator import estimate_case_cost_and_time


def test_complete_estimate_sums_explicit_costs_and_compares_constraints():
    result = estimate_case_cost_and_time(
        labour_cost_pkr=500, parts_cost_pkr=300, inspection_cost_pkr=100,
        testing_cost_pkr=50, other_cost_pkr=0, estimated_days=2,
        budget_pkr=1000, deadline_days=3, source_note="Technician worksheet",
    )
    assert result["estimated_cost_pkr"] == 950
    assert result["estimated_days"] == 2
    assert result["budget_comparison"] == "Provisional estimate within budget"
    assert result["deadline_comparison"] == "Provisional estimate within deadline"
    assert "not independently verified" in result["verification_status"].lower()


def test_missing_cost_is_not_treated_as_zero():
    result = estimate_case_cost_and_time(
        labour_cost_pkr=100, parts_cost_pkr=0, inspection_cost_pkr=0,
        testing_cost_pkr=0, estimated_days=1,
    )
    assert result["estimated_cost_pkr"] is None
    assert result["missing_cost_fields"] == ["other_cost_pkr"]
    assert result["budget_comparison"] == "Undetermined"


def test_missing_days_keeps_estimate_incomplete():
    result = estimate_case_cost_and_time(
        labour_cost_pkr=100, parts_cost_pkr=0, inspection_cost_pkr=0,
        testing_cost_pkr=0, other_cost_pkr=0,
    )
    assert result["estimated_cost_pkr"] == 100
    assert result["estimated_days"] is None
    assert result["status"] == "incomplete"


@pytest.mark.parametrize("value", [-1, float("inf"), "abc"])
def test_invalid_cost_rejected(value):
    with pytest.raises(ValueError):
        estimate_case_cost_and_time(labour_cost_pkr=value)


def test_invalid_days_rejected():
    with pytest.raises(ValueError):
        estimate_case_cost_and_time(estimated_days=1.5)
