import asyncio
import json
import math
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import streamlit as st

from backend.database import initialize_database
from backend.constraint_evaluator import evaluate_constraints
from backend.safety_screening import screen_safety
from backend.schemas import Assessment
from backend.services import get_all_cases, get_case, save_assessment, save_case_estimate
from models.classifier import predict_case
from cv.detector import WasteWiseDetector
from agent.agent import run_mcp_agent


# These objects live at module scope, so ordinary Streamlit reruns do not
# terminate a running assessment. Worker threads never call st.*.
_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wastewise-assessment")
_JOBS = {}
_JOBS_LOCK = threading.RLock()
_DETECTOR = None
_DETECTOR_LOCK = threading.Lock()

REQUIRED_HEADINGS = {
    "CASE SUMMARY", "ML CLASSIFICATION EVIDENCE", "RETRIEVED REFERENCE KNOWLEDGE",
    "VISUAL MODEL PREDICTIONS", "COMPONENTS CONFIRMED IN THIS CASE",
    "REFERENCE-BASED REPURPOSING POSSIBILITIES", "PRELIMINARY RECOVERY PATHWAY",
    "BUDGET AND TIME EVALUATION", "MISSING INFORMATION", "SAFETY WARNINGS",
    "TECHNICIAN APPROVAL REQUIREMENTS", "PROVISIONAL FINAL RECOMMENDATION",
}


def _new_job(case_id):
    job_id = uuid.uuid4().hex
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "case_id": case_id, "state": "running", "status": "Starting assessment...",
            "report": "", "events": [], "evidence": None, "error": None,
            "pathway": None,
        }
    return job_id


def _set_job(job_id, **values):
    with _JOBS_LOCK:
        if job_id in _JOBS:
            _JOBS[job_id].update(values)


def _get_job(job_id):
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        return dict(job) if job else None


def _safe_detector():
    global _DETECTOR
    with _DETECTOR_LOCK:
        if _DETECTOR is None:
            _DETECTOR = WasteWiseDetector()
        return _DETECTOR


def _number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _heading(line):
    line = re.sub(r"^[\s#>*`]+", "", line or "")
    line = re.sub(r"[*_`]+", "", line).strip()
    line = re.sub(r"^\s*\d{1,2}\s*[.):\-]\s*", "", line)
    return line.strip(" :.-#").upper()


def extract_report_section(report, heading):
    lines = (report or "").splitlines()
    start = next((i + 1 for i, line in enumerate(lines) if _heading(line) == heading.upper()), None)
    if start is None:
        return ""
    body = []
    for line in lines[start:]:
        if _heading(line) in REQUIRED_HEADINGS:
            break
        body.append(line)
    return "\n".join(body).strip()


def _parse_cost(text, label, whole=False):
    if not str(text or "").strip():
        return None
    value = _number(text)
    if value is None or value < 0:
        raise ValueError(f"{label} must be a finite non-negative number.")
    if whole and (value <= 0 or not value.is_integer()):
        raise ValueError(f"{label} must be a positive whole number.")
    return int(value) if whole else round(value, 2)


def _pathway(report, safety_flag):
    section = extract_report_section(report, "PRELIMINARY RECOVERY PATHWAY")
    match = re.search(r"recommended pathway\s*:\s*(.+)", section, re.IGNORECASE)
    recommendation = match.group(1).strip() if match else section.strip()
    low = recommendation.lower()
    if "inspection before selection" in low:
        return "Inspection before selection"
    if safety_flag:
        return "Specialist inspection/recycling"
    for phrase, label in (
        ("component repurposing candidate", "Component repurposing candidate"),
        ("parts-recovery candidate", "Parts-recovery candidate"),
        ("repair candidate", "Repair candidate"),
        ("specialist inspection", "Specialist inspection/recycling"),
    ):
        if phrase in low:
            return label
    return "Inspection before selection"


def _build_knowledge_query(case):
    parts = [case.get("equipment_type"), case.get("description"), case.get("desired_function"),
             case.get("technical_constraints"), "repair methods component identification testing",
             "reusable electronic components recovery", "electronic component repurposing circuit applications",
             "specialist inspection electronic waste recycling"]
    return " ".join(str(p).strip() for p in parts if p and str(p).strip())


def _execute_assessment(job_id, case, cost_inputs):
    case_id = case["case_id"]
    image_path = case.get("image_path")
    try:
        if image_path and Path(image_path).is_file():
            _set_job(job_id, status="Analysing saved image with YOLO...")
            visual_evidence = _safe_detector().analyze_image(image_path)
            visual_status = "completed"

        else:
            visual_evidence = {
                "status": "No saved image available"
            }
            visual_status = "not_uploaded"

        safety_text = "\n".join(
            str(case.get(key) or "")
            for key in (
                "equipment_type",
                "description",
                "desired_function",
                "technical_constraints",
            )
        )

        safety_result = screen_safety(safety_text)

        ml_result = predict_case(
            equipment_type=case["equipment_type"],
            symptom=case["description"],
            visible_condition="Not independently verified",
            inspection_category="Not inspected",
        )

        probabilities = (
            ml_result.get("class_probabilities", {})
            if isinstance(ml_result, dict)
            else {}
        )

        uncertain = (
            bool(ml_result.get("uncertain", False))
            if isinstance(ml_result, dict)
            else True
        )

        budget = _number(case.get("budget_pkr"))
        deadline = _number(case.get("turnaround_days"))

        deadline_days = (
            int(deadline)
            if deadline is not None
            and deadline > 0
            and deadline.is_integer()
            else None
        )

        constraint_result = (
            evaluate_constraints(
                budget_pkr=budget,
                deadline_days=deadline_days,
                verified_cost_pkr=None,
                verified_days=None,
                safety_flag=bool(
                    safety_result.get("safety_flag")
                ),
            )
            if budget is not None and deadline_days is not None
            else {
                "budget_status": "Undetermined",
                "deadline_status": "Undetermined",
                "overall_feasibility": "Undetermined",
                "note": (
                    "Verified cost and completion time "
                    "have not been established."
                ),
            }
        )

        cost_inputs = dict(cost_inputs)

        save_case_estimate(
            case_id,
            cost_inputs,
        )

        knowledge_query = _build_knowledge_query(case)

        prompt_data = {
            "case_id": case_id,
            "equipment_type": case["equipment_type"],
            "case_description": case["description"],
            "knowledge_query": knowledge_query,
            "budget_pkr": budget,
            "deadline_days": deadline_days,
            "desired_function": case.get("desired_function"),
            "technical_constraints": case.get(
                "technical_constraints"
            ),
            "safety_flag": bool(
                safety_result.get("safety_flag")
            ),
            "visual_analysis_status": visual_status,
            "visual_evidence": visual_evidence,
            "naive_bayes_uncertain": uncertain,
            "naive_bayes_predicted_class": (
                ml_result.get(
                    "predicted_class",
                    "Undetermined",
                )
            ),
            "naive_bayes_class_probabilities": probabilities,
            **cost_inputs,
        }

        prompt = f"""
        You are the WasteWise AI electronic-waste recovery decision-support agent.

        Produce a complete, evidence-based preliminary assessment for the registered case.

        CASE AND EVIDENCE:
        WASTEWISE_INPUT_JSON_BEGIN
        {json.dumps(prompt_data, ensure_ascii=False, indent=2, default=str)}
        WASTEWISE_INPUT_JSON_END

        MANDATORY FOUR-PATHWAY EVALUATION:

        Evaluate EACH pathway independently. Do not omit a pathway simply because
        the Naive Bayes classifier is uncertain or because another pathway is
        currently recommended.

        PATHWAY 1 — REPAIR EXISTING DEVICE:
        Evaluate:
        - Whether the reported fault could potentially be repairable.
        - What inspection and diagnostic tests are needed.
        - Which observations would support or reject repair.
        - Potential benefits, risks, missing evidence, cost and time considerations.

        PATHWAY 2 — RECOVER REUSABLE PARTS:
        Evaluate:
        - Which visually predicted components might be candidates for testing.
        - Which components require identification and functional verification.
        - What tests and technician checks are required before recovery.
        - Potential benefits, risks, missing evidence, cost and time considerations.

        PATHWAY 3 — REPURPOSE COMPONENTS / NEW DEVICE IDEATION:
        Evaluate:
        - Whether potentially functional components could support the desired
          function or another practical application.
        - Possible circuit or device concepts, clearly labelled as ideas.
        - Compatibility, electrical requirements and testing that must be verified.
        - Potential benefits, risks, missing evidence, cost and time considerations.

        PATHWAY 4 — SPECIALIST INSPECTION / RECYCLING:
        Evaluate:
        - Whether specialist inspection should happen first.
        - Which safety and diagnostic checks are needed.
        - When specialist repair, component recovery or recycling may be appropriate.
        - Potential benefits, risks, missing evidence, cost and time considerations.

        DECISION RULES:

        1. Give every pathway its own explicit status:
           - Candidate
           - Conditional candidate
           - Not currently supported by evidence
           - Requires specialist inspection

        2. Do not say a pathway is impossible or not viable merely because
           evidence is missing. Say "not yet established" or
           "cannot currently be determined."

        3. Compare the four pathways using:
           - Available evidence
           - Technical feasibility
           - Required verification
           - Safety considerations
           - Provisional cost
           - Provisional time
           - User's desired function and constraints

        4. Give ONE preliminary preferred pathway when the evidence supports it.
           If the evidence is insufficient to select repair, parts recovery or
           repurposing, recommend inspection before selection and explain why.

        5. Naive Bayes is supporting baseline evidence only.
           Report its probabilities and uncertainty accurately.
           Its top class is not automatically the final recommendation.
           Its uncertainty must never prevent the four-pathway evaluation or a
           provisional pathway recommendation when evidence supports one.

        6. YOLO detections are visual predictions, not confirmed identities,
           physical quantities, component condition or electrical functionality.
           Mention possible overlapping detections where relevant.

        7. Use retrieved knowledge when available.
           Explain which retrieved records support a possibility.
           Do not claim retrieval succeeded if no records were returned.
           Do not invent datasheets, citations, specifications or engineering facts.

        8. Cost and time:
           - Add the five entered cost categories only when all five are provided.
           - Compare the provisional total with the registered budget.
           - Compare entered workdays with the registered deadline.
           - Explicitly label operator-entered figures as provisional and unverified.
           - Do not present provisional estimates as verified feasibility.

        9. Safety:
           - A negative keyword screen does not establish electrical safety.
           - Never infer electrical safety from an image.
           - Technician approval and appropriate testing are mandatory before
             repair, reuse, recovery or operation.

        10. Do not invent faults, component identities, test results, costs,
            specifications or successful repairs.

        REPORT FORMAT:

        Return exactly these 12 headings in this order:

        1. CASE SUMMARY
        2. ML CLASSIFICATION EVIDENCE
        3. RETRIEVED REFERENCE KNOWLEDGE
        4. VISUAL MODEL PREDICTIONS
        5. COMPONENTS CONFIRMED IN THIS CASE
        6. REFERENCE-BASED REPURPOSING POSSIBILITIES
        7. PRELIMINARY RECOVERY PATHWAY
        8. BUDGET AND TIME EVALUATION
        9. MISSING INFORMATION
        10. SAFETY WARNINGS
        11. TECHNICIAN APPROVAL REQUIREMENTS
        12. PROVISIONAL FINAL RECOMMENDATION

        In section 7, include all four pathways, their individual statuses,
        supporting evidence, limitations and a comparison.

        Begin section 7 with exactly one of these labels:

        Recommended pathway: Repair candidate
        Recommended pathway: Parts-recovery candidate
        Recommended pathway: Component repurposing candidate
        Recommended pathway: Specialist inspection/recycling
        Recommended pathway: Inspection before selection

        The recommendation must be consistent with the case evidence.
        """

        events = []
        _set_job(job_id, status="Running MCP tools and Qwen assessment...")

        # Callbacks only update the thread-safe job registry. They never call Streamlit.
        def on_token(cumulative_text):
            _set_job(job_id, report=str(cumulative_text))

        def on_event(event):
            events.append(event)
            _set_job(job_id, events=list(events))

        result = asyncio.run(
            run_mcp_agent(
                prompt,
                visual_evidence=(
                    visual_evidence
                    if visual_status == "completed"
                    else None
                ),
                on_token=on_token,
                on_event=on_event,
            )
        )

        if not result or not result.strip():
            raise RuntimeError(
                "The AI returned an empty assessment."
            )

        _set_job(job_id, report=result, status="Saving assessment...")

        estimate_total = None

        cost_values = [
            cost_inputs["labour_cost_pkr"],
            cost_inputs["parts_cost_pkr"],
            cost_inputs["inspection_cost_pkr"],
            cost_inputs["testing_cost_pkr"],
            cost_inputs["other_cost_pkr"],
        ]

        if all(value is not None for value in cost_values):
            estimate_total = round(
                sum(cost_values),
                2,
            )

        estimate_days = cost_inputs["estimated_days"]

        safety_flag = bool(
            safety_result.get("safety_flag")
        )

        pathway = _pathway(
            result,
            safety_flag,
        )

        missing = (
            extract_report_section(
                result,
                "MISSING INFORMATION",
            )
            or (
                "Physical inspection, component identity and condition, "
                "compatibility, verified cost and completion time "
                "remain outstanding."
            )
        )

        warnings = safety_result.get(
            "safety_status",
            "Preliminary screening completed.",
        )

        warnings += (
            "; screening is not an electrical safety diagnosis. "
            "Technician approval required."
        )

        record = Assessment(
            case_id=case_id,
            predicted_class=str(
                ml_result.get(
                    "predicted_class",
                    "Undetermined",
                )
            ),
            recommended_pathway=pathway,
            estimated_cost_pkr=estimate_total,
            estimated_days=estimate_days,
            safety_warnings=warnings,
            missing_information=missing,
            ai_reasoning=result,
        )

        save_assessment(record)

        evidence = {
            "knowledge_query": knowledge_query,
            "safety_screening": safety_result,
            "naive_bayes": ml_result,
            "python_verified_constraints": constraint_result,
            "visual_predictions": visual_evidence,
            "mcp_events": events,
            "operator_estimate_inputs": cost_inputs,
            "provisional_total_pkr": estimate_total,
            "provisional_days": estimate_days,
            "saved_pathway": pathway,
        }
        _set_job(job_id, state="completed", status=f"Assessment saved. Provisional pathway: {pathway}", evidence=evidence, pathway=pathway, report=result)

    except Exception as exc:
        _set_job(job_id, state="failed", status="Assessment generation failed.", error=f"{type(exc).__name__}: {exc}")


@st.fragment(run_every="1s")
def _assessment_job_status(job_id):
    job = _get_job(job_id)
    if not job:
        st.warning("The assessment job is no longer available. You can start a new assessment.")
        return
    if job["state"] == "running":
        st.info(job.get("status", "Assessment is running..."))
        if job.get("report"):
            st.markdown(job["report"] + " ▌")
        if job.get("events"):
            with st.expander("Live MCP activity"):
                st.json(job["events"])
    elif job["state"] == "completed":
        st.success(job.get("status", "Assessment completed and saved."))
        st.markdown(job.get("report", ""))
        with st.expander("Supporting evidence"):
            st.json(job.get("evidence") or {})
    else:
        st.error(job.get("status", "Assessment failed."))
        st.code(job.get("error") or "No error details were recorded.")
        if job.get("report"):
            st.markdown("### Partial model output")
            st.markdown(job["report"])


def show_ai_assessment():
    initialize_database()
    st.title("AI Case Assessment")
    cases = get_all_cases()
    if not cases:
        st.info("No registered cases. Register a case first.")
        return

    options = {f"{row['case_id']} — {row['equipment_type']}": row["case_id"] for row in cases}
    selected = st.selectbox("Select a registered case", list(options))
    case_id = options[selected]
    case = get_case(case_id)
    if not case:
        st.error("Selected case could not be loaded.")
        return

    st.subheader("Saved Case Details")
    c1, c2 = st.columns(2)
    with c1:
        st.write("**Case ID:**", case_id)
        st.write("**Equipment:**", case["equipment_type"])
        st.write("**Description:**", case["description"])
        st.write("**Desired function:**", case.get("desired_function") or "Not provided")
    with c2:
        st.write("**Budget:**", f"{case['budget_pkr']} PKR" if case.get("budget_pkr") is not None else "Unknown")
        st.write("**Turnaround:**", f"{case['turnaround_days']} days" if case.get("turnaround_days") else "Unknown")
        st.write("**Constraints:**", case.get("technical_constraints") or "Not provided")

    image_path = case.get("image_path")
    if image_path and Path(image_path).is_file():
        st.image(image_path, caption="Image saved during case registration", width="stretch")
    else:
        st.warning("This case has no saved image. Attach one before assessment using the case registration workflow.")

    st.subheader("Saved Provisional Cost and Turnaround Inputs")
    st.caption("Blank means unknown. Enter zero only when a category is explicitly confirmed to have no charge.")
    a, b = st.columns(2)
    with a:
        labour = st.text_input("Labour cost (PKR)", value="" if case.get("labour_cost_pkr") is None else str(case["labour_cost_pkr"]), key=f"labour_{case_id}")
        parts = st.text_input("Parts cost (PKR)", value="" if case.get("parts_cost_pkr") is None else str(case["parts_cost_pkr"]), key=f"parts_{case_id}")
        inspection = st.text_input("Inspection cost (PKR)", value="" if case.get("inspection_cost_pkr") is None else str(case["inspection_cost_pkr"]), key=f"inspection_{case_id}")
    with b:
        testing = st.text_input("Testing cost (PKR)", value="" if case.get("testing_cost_pkr") is None else str(case["testing_cost_pkr"]), key=f"testing_{case_id}")
        other = st.text_input("Transport/recycling/other cost (PKR)", value="" if case.get("other_cost_pkr") is None else str(case["other_cost_pkr"]), key=f"other_{case_id}")
        days = st.text_input("Estimated workdays", value="" if case.get("estimate_days") is None else str(case["estimate_days"]), key=f"days_{case_id}")
    source = st.text_input("Estimate source/reference", value=case.get("estimate_source_note") or "", key=f"source_{case_id}")

    def read_cost_inputs():
        return {
            "labour_cost_pkr": _parse_cost(labour, "Labour cost"),
            "parts_cost_pkr": _parse_cost(parts, "Parts cost"),
            "inspection_cost_pkr": _parse_cost(inspection, "Inspection cost"),
            "testing_cost_pkr": _parse_cost(testing, "Testing cost"),
            "other_cost_pkr": _parse_cost(other, "Other cost"),
            "estimated_days": _parse_cost(days, "Estimated workdays", whole=True),
            "source_note": source.strip() or None,
        }

    if st.button("Save Cost and Time Inputs", key=f"save_est_{case_id}"):
        try:
            save_case_estimate(case_id, read_cost_inputs())
            st.success("Cost and time inputs saved to this case.")
        except Exception as exc:
            st.error(f"Could not save estimate inputs: {exc}")

    active_job_id = st.session_state.get("ww_assessment_job_id")
    active_job = _get_job(active_job_id) if active_job_id else None
    same_case_running = bool(active_job and active_job.get("case_id") == case_id and active_job.get("state") == "running")

    if st.button("Generate AI Assessment", type="primary", width="stretch", disabled=same_case_running):
        try:
            snapshot = dict(case)
            inputs = read_cost_inputs()
            save_case_estimate(case_id, inputs)
            job_id = _new_job(case_id)
            st.session_state.ww_assessment_job_id = job_id
            _EXECUTOR.submit(_execute_assessment, job_id, snapshot, inputs)
            st.rerun()
        except Exception as exc:
            st.error(f"Could not start assessment: {exc}")

    # A job continues in its worker even when this page is not displayed.
    # On returning, this fragment reconnects to the same job and refreshes status.
    active_job_id = st.session_state.get("ww_assessment_job_id")
    active_job = _get_job(active_job_id) if active_job_id else None
    if active_job and active_job.get("case_id") == case_id:
        st.divider()
        st.subheader("Assessment progress and result")
        _assessment_job_status(active_job_id)
