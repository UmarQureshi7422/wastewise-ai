
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = BASE_DIR / "data" / "wastewise.db"


def get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection


def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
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

    cursor.execute("""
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

    cursor.execute("""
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

    cursor.execute("""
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

    cursor.execute("PRAGMA foreign_keys = ON")

    connection.commit()
    connection.close()

    print("WasteWise AI database initialized successfully.")


if __name__ == "__main__":
    initialize_database()
