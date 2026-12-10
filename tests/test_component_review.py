
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from backend.services import (
    save_component,
    save_technician_review
)


def test_component_and_review():

    component_id = save_component(
        case_id="WW_TEST_001",
        component_name="Electric motor",
        condition="Unknown",
        specifications="Not yet verified",
        verification_status="Unverified"
    )

    review_id = save_technician_review(
        case_id="WW_TEST_001",
        technician_name="Test Technician",
        review_status="Pending",
        review_notes="Awaiting physical inspection"
    )

    assert component_id is not None
    assert review_id is not None

    print("Component and technician review tests passed.")


if __name__ == "__main__":
    test_component_and_review()
