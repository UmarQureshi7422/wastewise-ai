
from contextlib import contextmanager
import math

from backend.database import get_connection


@contextmanager
def _db():
    connection = get_connection()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_case(case):
    with _db() as connection:
        connection.execute("""
            INSERT INTO cases (
                case_id, equipment_type, description, budget_pkr,
                turnaround_days, desired_function, technical_constraints,
                image_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            case.case_id, case.equipment_type, case.description,
            case.budget_pkr, case.turnaround_days, case.desired_function,
            case.technical_constraints, getattr(case, "image_path", None)
        ))
    return True


def get_case(case_id):
    with _db() as connection:
        row = connection.execute(
            "SELECT * FROM cases WHERE case_id = ?", (case_id,)
        ).fetchone()
        return dict(row) if row else None


def get_all_cases():
    with _db() as connection:
        return [
            dict(row) for row in connection.execute(
                "SELECT * FROM cases ORDER BY created_at DESC"
            ).fetchall()
        ]


def save_case_estimate(case_id, estimate):
    fields = (
        "labour_cost_pkr", "parts_cost_pkr", "inspection_cost_pkr",
        "testing_cost_pkr", "other_cost_pkr", "estimated_days", "source_note"
    )
    values = [estimate.get(name) for name in fields]

    with _db() as connection:
        cursor = connection.execute("""
            UPDATE cases SET labour_cost_pkr=?, parts_cost_pkr=?,
                inspection_cost_pkr=?, testing_cost_pkr=?, other_cost_pkr=?,
                estimate_days=?, estimate_source_note=?
            WHERE case_id=?
        """, (*values, case_id))

        if cursor.rowcount == 0:
            raise ValueError(f"Case not found: {case_id}")

    return True


def save_assessment(assessment):
    with _db() as connection:
        cursor = connection.execute("""
            INSERT INTO assessments (
                case_id, predicted_class, recommended_pathway,
                estimated_cost_pkr, estimated_days, safety_warnings,
                missing_information, ai_reasoning
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            assessment.case_id, assessment.predicted_class,
            assessment.recommended_pathway, assessment.estimated_cost_pkr,
            assessment.estimated_days, assessment.safety_warnings,
            assessment.missing_information, assessment.ai_reasoning
        ))
        return cursor.lastrowid


def save_component(
    case_id,
    component_name,
    condition=None,
    specifications=None,
    verification_status="Unverified"
):
    with _db() as connection:
        cursor = connection.execute("""
            INSERT INTO components (
                case_id, component_name, condition,
                specifications, verification_status
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            case_id, component_name, condition,
            specifications, verification_status
        ))
        return cursor.lastrowid


def save_technician_review(
    case_id, technician_name, review_status, review_notes=None
):
    with _db() as connection:
        cursor = connection.execute("""
            INSERT INTO technician_reviews (
                case_id, technician_name, review_status, review_notes
            ) VALUES (?, ?, ?, ?)
        """, (
            case_id, technician_name, review_status, review_notes
        ))
        return cursor.lastrowid


def save_electrical_measurement(
    case_id,
    component_type,
    measurement_name,
    measured_value,
    unit,
    test_result="Not evaluated",
    component_label=None,
    expected_min=None,
    expected_max=None,
    test_method=None,
    test_conditions=None,
    reference_source=None,
    technician_name=None,
    notes=None
):
    """Save one electrical measurement against a registered case."""

    if not case_id or not component_type or not measurement_name:
        raise ValueError(
            "Case ID, component type and measurement name are required."
        )

    if not test_result or not isinstance(test_result, str):
        raise ValueError("A test result/status is required.")

    def validate_number(value, field):
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError(f"{field} must be numeric.")
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{field} must be numeric.")
        if not math.isfinite(number):
            raise ValueError(f"{field} must be finite.")
        return number

    measured_value = validate_number(measured_value, "Measured value")
    expected_min = validate_number(expected_min, "Expected minimum")
    expected_max = validate_number(expected_max, "Expected maximum")

    if expected_min is not None and expected_max is not None:
        if expected_min > expected_max:
            raise ValueError(
                "Expected minimum cannot exceed expected maximum."
            )

    with _db() as connection:
        case = connection.execute(
            "SELECT case_id FROM cases WHERE case_id = ?",
            (case_id,)
        ).fetchone()

        if not case:
            raise ValueError(f"Case not found: {case_id}")

        cursor = connection.execute("""
            INSERT INTO electrical_measurements (
                case_id, component_type, component_label,
                measurement_name, measured_value, unit,
                expected_min, expected_max, test_result,
                test_method, test_conditions, reference_source,
                technician_name, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            case_id, component_type, component_label,
            measurement_name, measured_value, unit,
            expected_min, expected_max, test_result,
            test_method, test_conditions, reference_source,
            technician_name, notes
        ))

        return cursor.lastrowid


def get_electrical_measurements(case_id):
    """Retrieve all electrical measurements for one case."""

    with _db() as connection:
        rows = connection.execute("""
            SELECT *
            FROM electrical_measurements
            WHERE case_id = ?
            ORDER BY created_at DESC, measurement_id DESC
        """, (case_id,)).fetchall()

        return [dict(row) for row in rows]
