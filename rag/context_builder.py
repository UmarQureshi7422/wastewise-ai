
from rag.retriever import retrieve_knowledge


def build_rag_context(
    query: str,
    top_k: int = 5
) -> str:
    """Retrieve knowledge and format it with source traceability."""

    results = retrieve_knowledge(query, top_k=top_k)

    if not results:
        return (
            "KNOWLEDGE RETRIEVAL:\n"
            "No relevant records were found.\n"
            "Do not invent missing technical information."
        )

    sections = [
        "RETRIEVED KNOWLEDGE",
        "IMPORTANT: The current knowledge base contains "
        "illustrative records, not verified engineering evidence.",
        "Use these records as preliminary reference material only.",
        "Do not present illustrative information as confirmed facts.",
        ""
    ]

    for index, result in enumerate(results, start=1):
        metadata = result.get("metadata", {})

        sections.extend([
            f"Record {index}",
            f"Record ID: {result['id']}",
            f"Record type: {metadata.get('record_type', 'Unknown')}",
            f"Source type: {metadata.get('source_type', 'Unknown')}",
            f"Similarity distance: {result['distance']:.4f}",
            "Content:",
            result["document"],
            ""
        ])

    sections.extend([
        "INSTRUCTIONS:",
        "- Distinguish illustrative records from verified evidence.",
        "- Do not invent component specifications, costs, or repair times.",
        "- Identify missing information explicitly.",
        "- Require technician verification before reuse or repair."
    ])

    return "\n".join(sections)


if __name__ == "__main__":
    question = "How can a recovered sensor module be repurposed?"
    print(build_rag_context(question))
