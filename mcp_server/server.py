
import sys
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver import MCPServer


PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from backend.services import (
    get_case,
    get_all_cases,
    get_electrical_measurements,
)
from backend.electrical_diagnostics import evaluate_case_measurements
from backend.constraint_evaluator import evaluate_constraints
from backend.cost_estimator import estimate_case_cost_and_time
from rag.retriever import retrieve_knowledge


VALID_RECORD_TYPES = {"repair", "component", "repurposing"}


mcp = MCPServer(
    "WasteWise AI MCP Server",
    instructions=(
        "Provides controlled tools for WasteWise AI case retrieval, "
        "electrical measurement retrieval and evaluation, knowledge search, "
        "and constraint evaluation. "
        "Electrical measurements are supporting evidence only. "
        "Illustrative measurements must never be treated as real test results. "
        "For knowledge searches, record_type must be one of: "
        "repair, component, or repurposing. "
        "Use record_type=None for all categories. "
        "'Illustrative' describes the source type, not the record type."
    )
)


@mcp.tool()
def get_case_details(case_id: str) -> dict:
    """Retrieve registered information for a WasteWise AI case."""

    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("A valid case ID is required.")

    case = get_case(case_id.strip())

    if case is None:
        return {
            "found": False,
            "message": f"No case found with ID {case_id}."
        }

    return {
        "found": True,
        "case": case
    }


@mcp.tool()
def list_registered_cases(limit: int = 20) -> dict:
    """List recently registered WasteWise AI cases."""

    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("Limit must be an integer.")

    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    cases = get_all_cases()

    return {
        "total_cases": len(cases),
        "returned_cases": min(len(cases), limit),
        "cases": cases[:limit]
    }


@mcp.tool()
def get_case_electrical_measurements(case_id: str) -> dict:
    """
    Retrieve and evaluate electrical measurements saved for a case.

    Measurements are supporting evidence, not complete fault diagnoses
    or electrical safety certifications.
    """

    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("A valid case ID is required.")

    case_id = case_id.strip()

    case = get_case(case_id)

    if case is None:
        return {
            "found": False,
            "case_id": case_id,
            "message": "No registered case exists with this ID."
        }

    measurements = get_electrical_measurements(case_id)

    evaluation = evaluate_case_measurements(measurements)

    illustrative_ids = [
        item["measurement_id"]
        for item in measurements
        if (
            "illustrative" in str(item.get("test_conditions") or "").lower()
            or "illustrative" in str(item.get("reference_source") or "").lower()
            or "illustrative" in str(item.get("notes") or "").lower()
        )
    ]

    return {
        "found": True,
        "case_id": case_id,
        "total_saved_measurements": len(measurements),
        "measurements": measurements,
        "evaluation": evaluation,
        "illustrative_measurement_ids": illustrative_ids,
        "evidence_warning": (
            "Measurements identified as illustrative are software test data, "
            "not real electrical test results. All measurements require "
            "technician verification. Reference-range comparisons do not "
            "establish component functionality or electrical safety."
        )
    }


@mcp.tool()
def search_waste_knowledge(
    query: str,
    top_k: int = 5,
    record_type: Optional[str] = None
) -> dict:
    """
    Search the WasteWise AI RAG knowledge base.

    Valid record_type values:
    - repair
    - component
    - repurposing

    Use None to search all record categories.
    'Illustrative' is a source_type, not a record_type.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("A non-empty knowledge search query is required.")

    if isinstance(top_k, bool) or not isinstance(top_k, int):
        raise ValueError("top_k must be an integer.")

    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20.")

    if record_type is not None:
        if not isinstance(record_type, str):
            raise ValueError(
                "record_type must be repair, component, repurposing, or None."
            )

        record_type = record_type.strip().lower()

        if record_type not in VALID_RECORD_TYPES:
            raise ValueError(
                "Invalid record_type. Allowed values: "
                "repair, component, repurposing. "
                "Use None to search all categories. "
                "'Illustrative' is a source type, not a record type."
            )

    results = retrieve_knowledge(
        query=query.strip(),
        top_k=top_k,
        record_type=record_type
    )

    return {
        "query": query.strip(),
        "results_found": len(results),
        "results": results,
        "evidence_note": (
            "Retrieved records are reference knowledge. "
            "They do not confirm component identity, condition, "
            "or functionality in a registered case. "
            "Records marked Illustrative are illustrative references, "
            "not verified engineering evidence."
        )
    }


@mcp.tool()
def evaluate_case_constraints(
    budget_pkr: float,
    deadline_days: int,
    verified_cost_pkr: Optional[float] = None,
    verified_days: Optional[int] = None,
    safety_flag: bool = False
) -> dict:
    """Evaluate budget, deadline and safety using supplied evidence."""

    return evaluate_constraints(
        budget_pkr=budget_pkr,
        deadline_days=deadline_days,
        verified_cost_pkr=verified_cost_pkr,
        verified_days=verified_days,
        safety_flag=safety_flag
    )


@mcp.tool()
def estimate_case_cost_and_time_tool(
    labour_cost_pkr: Optional[float] = None,
    parts_cost_pkr: Optional[float] = None,
    inspection_cost_pkr: Optional[float] = None,
    testing_cost_pkr: Optional[float] = None,
    other_cost_pkr: Optional[float] = None,
    estimated_days: Optional[int] = None,
    source_note: Optional[str] = None,
    budget_pkr: Optional[float] = None,
    deadline_days: Optional[int] = None,
) -> dict:
    """Calculate a provisional estimate only from explicitly supplied values."""

    return estimate_case_cost_and_time(
        labour_cost_pkr=labour_cost_pkr,
        parts_cost_pkr=parts_cost_pkr,
        inspection_cost_pkr=inspection_cost_pkr,
        testing_cost_pkr=testing_cost_pkr,
        other_cost_pkr=other_cost_pkr,
        estimated_days=estimated_days,
        source_note=source_note,
        budget_pkr=budget_pkr,
        deadline_days=deadline_days,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
