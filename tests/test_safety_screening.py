
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest
from backend.safety_screening import screen_safety


@pytest.mark.parametrize(
    "description, expected_flag, expected_indicator",
    [
        ("Fan produces a burning smell.", True, "burning"),
        ("Fan has exposed wiring.", True, "damaged_wiring"),
        ("Motor is overheating.", True, "overheating"),
        ("Smoke is coming from the motor.", True, "smoke"),
        ("Fan has no burning smell.", False, "burning"),
        ("There is no exposed wiring.", False, "damaged_wiring"),
        ("Fan has a burning smell and produces smoke.", True, None),
        ("Electric fan has weak airflow.", False, None),
        ("No visible issue, but the fan has a burning smell.", True, "burning"),
        ("No smoke, but the motor is overheating.", True, "overheating"),
        ("The motor is not overheating.", False, "overheating"),
        ("No smoke is coming from the motor.", False, "smoke"),
    ]
)
def test_safety_screening(
    description,
    expected_flag,
    expected_indicator
):
    result = screen_safety(description)

    assert result["safety_flag"] is expected_flag
    assert result["technician_inspection_required"] is True

    if expected_indicator is not None:
        if expected_flag:
            assert expected_indicator in result["detected_indicators"]
        else:
            assert expected_indicator not in result["detected_indicators"]

    if "burning smell and produces smoke" in description:
        assert "burning" in result["detected_indicators"]
        assert "smoke" in result["detected_indicators"]
