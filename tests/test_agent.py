
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.agent import (
    REQUIRED_SECTIONS,
    _complete_report,
    _split_sections,
)


def make_prompt(safety_flag=False, uncertain=False):
    safety = {
        "safety_flag": safety_flag,
        "warnings": ["Overheating indicator detected"] if safety_flag else [],
    }

    naive_bayes = {
        "uncertain": uncertain,
        "predicted_class": "Repair candidate",
    }

    constraints = {
        "budget_status": "Undetermined",
        "deadline_status": "Undetermined",
        "overall_feasibility": "Undetermined",
    }

    return (
        "PRELIMINARY SAFETY SCREENING\n"
        + json.dumps(safety)
        + "\nNAIVE BAYES CLASSIFICATION\n"
        + json.dumps(naive_bayes)
        + "\nDETERMINISTIC PYTHON CONSTRAINT RESULT\n"
        + json.dumps(constraints)
        + "\nVISUAL MODEL OUTPUT\n"
        + json.dumps({})
        + "\nEVIDENCE RULES\n"
        + "Use supplied evidence only.\n"
        + "WASTEWISE_INPUT_JSON_BEGIN\n"
        + json.dumps({
            "case_id": "TEST001",
            "safety_flag": safety_flag,
            "naive_bayes_uncertain": uncertain,
            "budget_pkr": 1000,
            "deadline_days": 3,
        })
        + "\nWASTEWISE_INPUT_JSON_END"
    )


def make_generated_report(pathway="Repair candidate"):
    sections = {
        "CASE SUMMARY": "Test case.",
        "ML CLASSIFICATION EVIDENCE": "Preliminary classifier output.",
        "RETRIEVED REFERENCE KNOWLEDGE": "Illustrative references only.",
        "VISUAL MODEL PREDICTIONS": "No visual evidence supplied.",
        "COMPONENTS CONFIRMED IN THIS CASE": "No components are confirmed in this case.",
        "REFERENCE-BASED REPURPOSING POSSIBILITIES": "Ideas require verification.",
        "PRELIMINARY RECOVERY PATHWAY": pathway,
        "BUDGET AND TIME EVALUATION": "Cost and turnaround are unknown.",
        "MISSING INFORMATION": "Physical inspection and verified estimates.",
        "SAFETY WARNINGS": "Preliminary screening information.",
        "TECHNICIAN APPROVAL REQUIREMENTS": "Technician approval is mandatory.",
        "PROVISIONAL FINAL RECOMMENDATION": "Proceed with the proposed pathway after review.",
    }

    return "\n\n".join(
        f"## {heading}\n\n{sections[heading]}"
        for heading in REQUIRED_SECTIONS
    )


def empty_tool_results():
    return {
        "get_case_details": {"status": "success", "result": "{}"},
        "search_waste_knowledge": {"status": "success", "result": "{}"},
        "evaluate_case_constraints": {
            "status": "success",
            "result": json.dumps({
                "budget_status": "Undetermined",
                "deadline_status": "Undetermined",
                "overall_feasibility": "Undetermined",
            }),
        },
    }


def complete_test_report(safety_flag=False, uncertain=False):
    prompt = make_prompt(safety_flag, uncertain)
    data = json.loads(
        prompt.split("WASTEWISE_INPUT_JSON_BEGIN\n", 1)[1]
        .split("\nWASTEWISE_INPUT_JSON_END", 1)[0]
    )

    return _complete_report(
        make_generated_report(),
        prompt,
        data,
        empty_tool_results(),
    )


def test_report_contains_all_twelve_sections_in_order():
    report = complete_test_report()
    sections = _split_sections(report)

    assert list(sections.keys()) == REQUIRED_SECTIONS
    assert all(sections[name].strip() for name in REQUIRED_SECTIONS)


def test_classifier_uncertainty_does_not_veto_qwen_pathway_recommendation():
    report = complete_test_report(uncertain=True)
    sections = _split_sections(report)

    pathway = sections["PRELIMINARY RECOVERY PATHWAY"].lower()
    recommendation = sections["PROVISIONAL FINAL RECOMMENDATION"].lower()

    assert "repair candidate" in pathway
    assert "provisional pathway recommendation" in sections["ML CLASSIFICATION EVIDENCE"].lower()
    assert "proceed with the proposed pathway" in recommendation


def test_safety_warning_overrides_generated_repair_pathway():
    report = complete_test_report(safety_flag=True)
    sections = _split_sections(report)

    pathway = sections["PRELIMINARY RECOVERY PATHWAY"].lower()
    recommendation = sections["PROVISIONAL FINAL RECOMMENDATION"].lower()

    assert "specialist inspection" in pathway
    assert "specialist inspection" in recommendation
    assert "do not" in recommendation


def test_safety_warning_takes_priority_over_classifier_uncertainty():
    report = complete_test_report(safety_flag=True, uncertain=True)
    sections = _split_sections(report)

    pathway = sections["PRELIMINARY RECOVERY PATHWAY"].lower()
    recommendation = sections["PROVISIONAL FINAL RECOMMENDATION"].lower()

    assert "specialist inspection" in pathway
    assert "specialist inspection" in recommendation


def test_unknown_cost_and_time_remain_undetermined():
    report = complete_test_report()
    sections = _split_sections(report)

    constraints = sections["BUDGET AND TIME EVALUATION"]

    assert "Undetermined" in constraints
    assert "verified_cost_pkr" not in constraints or "null" in constraints
    assert "verified_days" not in constraints or "null" in constraints


def test_technician_approval_remains_mandatory():
    report = complete_test_report()
    sections = _split_sections(report)

    approval = sections["TECHNICIAN APPROVAL REQUIREMENTS"].lower()

    assert "technician" in approval
    assert "mandatory" in approval



def test_provisional_estimate_is_reported_separately_from_verified_feasibility():
    prompt = make_prompt()
    data = json.loads(
        prompt.split("WASTEWISE_INPUT_JSON_BEGIN\n", 1)[1]
        .split("\nWASTEWISE_INPUT_JSON_END", 1)[0]
    )
    tools = empty_tool_results()
    tools["estimate_case_cost_and_time"] = {
        "status": "success",
        "result": json.dumps({
            "status": "complete",
            "estimated_cost_pkr": 2529,
            "estimated_days": 3,
            "budget_comparison": "Provisional estimate exceeds budget",
            "deadline_comparison": "Provisional estimate exceeds deadline",
            "source_note": "datasheet",
            "verification_status": "Not independently verified; technician confirmation required",
            "missing_cost_fields": [],
        }),
    }

    report = _complete_report(
        make_generated_report(),
        prompt,
        data,
        tools,
    )
    budget_section = _split_sections(report)["BUDGET AND TIME EVALUATION"]

    assert "PKR 2,529" in budget_section
    assert "3 day(s)" in budget_section
    assert "Provisional estimate exceeds budget" in budget_section
    assert "Provisional estimate exceeds deadline" in budget_section
    assert "verified-only constraint result remains Undetermined" in budget_section
