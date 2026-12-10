import pandas as pd
from pathlib import Path

files = {
    "Sample cases": "data/sample_cases.csv",
    "Components": "data/components.csv",
    "Repair knowledge": "knowledge/repair_knowledge.csv",
    "Repurposing knowledge": "knowledge/repurposing_knowledge.csv",
}

for name, file_path in files.items():
    print(f"\n--- {name} ---")

    path = Path(file_path)

    if not path.exists():
        print("ERROR: File not found")
        continue

    try:
        df = pd.read_csv(path)

        print("Rows:", len(df))
        print("Columns:", len(df.columns))
        print("Missing values:", df.isnull().sum().sum())
        print("Column names:", list(df.columns))

        if df.empty:
            print("WARNING: File contains no records")
        else:
            print("STATUS: Loaded successfully")

    except Exception as error:
        print("ERROR:", error)
