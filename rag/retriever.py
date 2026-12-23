
from pathlib import Path

import chromadb

from rag.embeddings import generate_embedding


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_DIRECTORY = PROJECT_ROOT / "data" / "chroma_db"
COLLECTION_NAME = "wastewise_knowledge"

ALLOWED_TYPES = {
    "component",
    "repair",
    "repurposing"
}


def retrieve_knowledge(
    query: str,
    top_k: int = 5,
    record_type: str | None = None
) -> list[dict]:
    """Retrieve relevant knowledge using semantic similarity."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
        raise ValueError("top_k must be a positive integer.")

    if record_type is not None and record_type not in ALLOWED_TYPES:
        raise ValueError(
            f"record_type must be one of {sorted(ALLOWED_TYPES)}"
        )

    if not DATABASE_DIRECTORY.exists():
        raise FileNotFoundError(
            "Knowledge database not found. Build it first."
        )

    client = chromadb.PersistentClient(
        path=str(DATABASE_DIRECTORY)
    )

    collection = client.get_collection(
        name=COLLECTION_NAME
    )

    total_records = collection.count()

    if total_records == 0:
        return []

    query_embedding = generate_embedding(query)

    query_options = {
        "query_embeddings": [query_embedding],
        "n_results": min(top_k, total_records),
        "include": ["documents", "metadatas", "distances"]
    }

    if record_type is not None:
        query_options["where"] = {
            "record_type": record_type
        }

    results = collection.query(**query_options)

    retrieved_records = []

    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for record_id, document, metadata, distance in zip(
        ids,
        documents,
        metadatas,
        distances
    ):
        retrieved_records.append({
            "id": record_id,
            "document": document,
            "metadata": metadata,
            "distance": float(distance)
        })

    return retrieved_records


if __name__ == "__main__":

    search_query = (
        "What information should be checked before "
        "reusing a microcontroller?"
    )

    results = retrieve_knowledge(
        query=search_query,
        top_k=5
    )

    print("\nWASTEWISE AI KNOWLEDGE RETRIEVAL")
    print("--------------------------------")

    print(f"Search: {search_query}")
    print(f"Results found: {len(results)}")

    for index, result in enumerate(results, start=1):
        print(f"\nRESULT {index}")
        print(f"ID: {result['id']}")
        print(f"Type: {result['metadata']['record_type']}")
        print(f"Distance: {result['distance']:.4f}")
        print("Knowledge:")
        print(result["document"])
