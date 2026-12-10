
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest
from backend.constraint_evaluator import evaluate_constraints


def test_unknown_cost_and_time():
    result = evaluate_constraints(
        budget_pkr=1000,
        deadline_days=3,
        verified_cost_pkr=None,
        verified_days=None,
        safety_flag=False
    )

    assert result["budget_status"] == "Undetermined"
    assert result["deadline_status"] == "Undetermined"
    assert result["overall_feasibility"] == "Undetermined"


def test_verified_cost_and_time_within_constraints():
    result = evaluate_constraints(
        budget_pkr=1000,
        deadline_days=3,
        verified_cost_pkr=600,
        verified_days=2,
        safety_flag=False
    )

    assert result["budget_status"] == "Within budget"
    assert result["remaining_budget_pkr"] == 400
    assert result["deadline_status"] == "Within deadline"
    assert result["overall_feasibility"] == "Meets supplied constraints"


def test_safety_flag_requires_review():
    result = evaluate_constraints(
        budget_pkr=1000,
        deadline_days=3,
        verified_cost_pkr=600,
        verified_days=2,
        safety_flag=True
    )

    assert result["overall_feasibility"] == "Safety review required"


def test_negative_budget_rejected():
    with pytest.raises(ValueError):
        evaluate_constraints(
            budget_pkr=-100,
            deadline_days=3
        )


def test_negative_repair_cost_rejected():
    with pytest.raises(ValueError):
        evaluate_constraints(
            budget_pkr=1000,
            deadline_days=3,
            verified_cost_pkr=-500
        )


def test_zero_turnaround_time_rejected():
    with pytest.raises(ValueError):
        evaluate_constraints(
            budget_pkr=1000,
            deadline_days=3,
            verified_days=0
        )
