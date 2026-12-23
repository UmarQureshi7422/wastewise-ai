
import csv
from pathlib import Path

import chromadb

from rag.embeddings import generate_embedding


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIRECTORY = PROJECT_ROOT / "data"
KNOWLEDGE_DIRECTORY = PROJECT_ROOT / "knowledge"

DATABASE_DIRECTORY = DATA_DIRECTORY / "chroma_db"
COLLECTION_NAME = "wastewise_knowledge"

KNOWLEDGE_FILES = [
    {
        "file": DATA_DIRECTORY / "components.csv",
        "record_type": "component",
        "id_column": "component_id"
    },
    {
        "file": KNOWLEDGE_DIRECTORY / "repair_knowledge.csv",
        "record_type": "repair",
        "id_column": "knowledge_id"
    },
    {
        "file": KNOWLEDGE_DIRECTORY / "repurposing_knowledge.csv",
        "record_type": "repurposing",
        "id_column": "idea_id"
    }
]


def load_knowledge_records():
    """Read all existing WasteWise knowledge CSV files."""

    records = []

    for source in KNOWLEDGE_FILES:
        file_path = source["file"]

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Knowledge file not found: {file_path}"
            )

        with file_path.open(
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            if not reader.fieldnames:
                raise ValueError(
                    f"CSV has no column headers: {file_path}"
                )

            for row in reader:
                record_id = row.get(source["id_column"], "").strip()

                if not record_id:
                    raise ValueError(
                        f"Missing record ID in {file_path}"
                    )

                document = "\n".join(
                    f"{key.replace('_', ' ').title()}: {value.strip()}"
                    for key, value in row.items()
                    if value and value.strip()
                )

                metadata = {
                    key: str(value).strip()
                    for key, value in row.items()
                    if value is not None
                }

                metadata["record_type"] = source["record_type"]
                metadata["record_id"] = record_id

                records.append({
                    "id": f'{source["record_type"]}_{record_id}',
                    "document": document,
                    "metadata": metadata
                })

    return records


def build_knowledge_base():
    """Generate embeddings and store knowledge in ChromaDB."""

    records = load_knowledge_records()

    if not records:
        raise ValueError("No knowledge records were found.")

    client = chromadb.PersistentClient(
        path=str(DATABASE_DIRECTORY)
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    ids = []
    documents = []
    metadatas = []
    embeddings = []

    print(f"Preparing {len(records)} knowledge records...")

    for index, record in enumerate(records, start=1):

        embedding = generate_embedding(record["document"])

        ids.append(record["id"])
        documents.append(record["document"])
        metadatas.append(record["metadata"])
        embeddings.append(embedding)

        print(
            f"Embedded {index}/{len(records)}: {record['id']}"
        )

    # Upsert makes repeated runs safe:
    # existing record IDs are updated rather than duplicated.
    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings
    )

    print("\nKNOWLEDGE BASE BUILD COMPLETE")
    print("-----------------------------")
    print(f"Records processed: {len(records)}")
    print(f"Records in collection: {collection.count()}")
    print(f"Database location: {DATABASE_DIRECTORY}")

    return collection.count()


if __name__ == "__main__":
    build_knowledge_base()
