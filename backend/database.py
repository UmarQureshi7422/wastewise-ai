
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = BASE_DIR / "data" / "wastewise.db"

CASE_ADDITIONS = {
    "image_path": "TEXT",
    "labour_cost_pkr": "REAL",
    "parts_cost_pkr": "REAL",
    "inspection_cost_pkr": "REAL",
    "testing_cost_pkr": "REAL",
    "other_cost_pkr": "REAL",
    "estimate_days": "INTEGER",
    "estimate_source_note": "TEXT",
}


def get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database():
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS cases (
                case_id TEXT PRIMARY KEY,
                equipment_type TEXT NOT NULL,
                description TEXT NOT NULL,
                budget_pkr REAL,
                turnaround_days INTEGER,
                desired_function TEXT,
                technical_constraints TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS assessments (
                assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                predicted_class TEXT,
                recommended_pathway TEXT,
                estimated_cost_pkr REAL,
                estimated_days INTEGER,
                safety_warnings TEXT,
                missing_information TEXT,
                ai_reasoning TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (case_id) REFERENCES cases(case_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS components (
                component_id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                component_name TEXT NOT NULL,
                condition TEXT,
                specifications TEXT,
                verification_status TEXT DEFAULT 'Unverified',
                FOREIGN KEY (case_id) REFERENCES cases(case_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS technician_reviews (
                review_id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                technician_name TEXT NOT NULL,
                review_status TEXT NOT NULL,
                review_notes TEXT,
                reviewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (case_id) REFERENCES cases(case_id)
            )
        """)

        # Electrical test measurements for registered e-waste cases.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS electrical_measurements (
                measurement_id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                component_type TEXT NOT NULL,
                component_label TEXT,
                measurement_name TEXT NOT NULL,
                measured_value REAL,
                unit TEXT,
                expected_min REAL,
                expected_max REAL,
                test_result TEXT NOT NULL,
                test_method TEXT,
                test_conditions TEXT,
                reference_source TEXT,
                technician_name TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (case_id)
                    REFERENCES cases(case_id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_electrical_measurements_case
            ON electrical_measurements(case_id)
        """)

        existing = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(cases)"
            )
        }

        for column, definition in CASE_ADDITIONS.items():
            if column not in existing:
                connection.execute(
                    f"ALTER TABLE cases ADD COLUMN {column} {definition}"
                )

    print(
        f"WasteWise AI database initialized: {DATABASE_PATH}"
    )


if __name__ == "__main__":
    initialize_database()
