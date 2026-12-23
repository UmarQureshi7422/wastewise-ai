
from rag.retriever import retrieve_knowledge

queries = [
    "What should be checked before reusing an Arduino microcontroller?",
    "How can an electric fan with weak airflow be assessed?",
    "How can a recovered sensor module be repurposed?"
]

for query in queries:
    print("\n" + "=" * 60)
    print("QUERY:", query)
    print("=" * 60)

    results = retrieve_knowledge(query, top_k=3)

    for result in results:
        print(
            result["id"],
            "| distance:",
            round(result["distance"], 4)
        )
