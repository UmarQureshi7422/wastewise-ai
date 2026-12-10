
import sys
import uuid
from pathlib import Path

# Add the project root to Python's import path
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from backend.schemas import Case
from backend.services import create_case, get_case, get_all_cases
from backend.database import get_connection


def test_database_services():

    # Generate a unique ID for every test execution
    test_case_id = f"WW_TEST_{uuid.uuid4().hex[:12]}"

    test_case = Case(
        case_id=test_case_id,
        equipment_type="Electric fan",
        description="Fan has weak airflow",
        budget_pkr=3000,
        turnaround_days=2,
        desired_function="Workshop cooling",
        technical_constraints="Low-cost solution"
    )

    try:
        # Create a test case
        create_case(test_case)

        # Verify that the case was saved
        saved_case = get_case(test_case_id)

        assert saved_case is not None
        assert saved_case["case_id"] == test_case_id
        assert saved_case["equipment_type"] == "Electric fan"
        assert saved_case["budget_pkr"] == 3000

        # Verify that the case appears in all registered cases
        all_cases = get_all_cases()

        assert any(
            case["case_id"] == test_case_id
            for case in all_cases
        )

        print("Database service tests passed successfully.")

    finally:
        # Delete only the record created by this test
        connection = get_connection()

        try:
            connection.execute(
                "DELETE FROM cases WHERE case_id = ?",
                (test_case_id,)
            )
            connection.commit()
        finally:
            connection.close()


if __name__ == "__main__":
    test_database_services()
