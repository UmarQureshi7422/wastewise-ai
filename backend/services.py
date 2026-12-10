
from backend.database import get_connection


def create_case(case):
    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO cases (
                case_id,
                equipment_type,
                description,
                budget_pkr,
                turnaround_days,
                desired_function,
                technical_constraints
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            case.case_id,
            case.equipment_type,
            case.description,
            case.budget_pkr,
            case.turnaround_days,
            case.desired_function,
            case.technical_constraints
        ))

        connection.commit()
        return True

    finally:
        connection.close()


def get_case(case_id):
    connection = get_connection()

    try:
        result = connection.execute(
            "SELECT * FROM cases WHERE case_id = ?",
            (case_id,)
        ).fetchone()

        return dict(result) if result else None

    finally:
        connection.close()


def get_all_cases():
    connection = get_connection()

    try:
        results = connection.execute(
            "SELECT * FROM cases ORDER BY created_at DESC"
        ).fetchall()

        return [dict(row) for row in results]

    finally:
        connection.close()


def save_assessment(assessment):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            INSERT INTO assessments (
                case_id,
                predicted_class,
                recommended_pathway,
                estimated_cost_pkr,
                estimated_days,
                safety_warnings,
                missing_information,
                ai_reasoning
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            assessment.case_id,
            assessment.predicted_class,
            assessment.recommended_pathway,
            assessment.estimated_cost_pkr,
            assessment.estimated_days,
            assessment.safety_warnings,
            assessment.missing_information,
            assessment.ai_reasoning
        ))

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def save_component(
    case_id,
    component_name,
    condition=None,
    specifications=None,
    verification_status="Unverified"
):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            INSERT INTO components (
                case_id,
                component_name,
                condition,
                specifications,
                verification_status
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            case_id,
            component_name,
            condition,
            specifications,
            verification_status
        ))

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def save_technician_review(
    case_id,
    technician_name,
    review_status,
    review_notes=None
):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            INSERT INTO technician_reviews (
                case_id,
                technician_name,
                review_status,
                review_notes
            )
            VALUES (?, ?, ?, ?)
        """, (
            case_id,
            technician_name,
            review_status,
            review_notes
        ))

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()
