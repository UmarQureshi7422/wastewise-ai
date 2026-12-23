
import asyncio
import json
import math
import os
import re
import sys
from pathlib import Path

import requests
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen3:4b-instruct-2507-q4_K_M"
MAX_TOOL_ROUNDS = 5
MAX_GENERATION_TOKENS = 1800

REQUIRED_SECTIONS = [
    "CASE SUMMARY",
    "ML CLASSIFICATION EVIDENCE",
    "RETRIEVED REFERENCE KNOWLEDGE",
    "VISUAL MODEL PREDICTIONS",
    "COMPONENTS CONFIRMED IN THIS CASE",
    "REFERENCE-BASED REPURPOSING POSSIBILITIES",
    "PRELIMINARY RECOVERY PATHWAY",
    "BUDGET AND TIME EVALUATION",
    "MISSING INFORMATION",
    "SAFETY WARNINGS",
    "TECHNICIAN APPROVAL REQUIREMENTS",
    "PROVISIONAL FINAL RECOMMENDATION",
]

PATHWAY_OPTIONS = [
    "Repair existing device",
    "Recover reusable parts",
    "Repurpose components / develop a new product",
    "Specialist inspection / recycling",
]

SYSTEM_PROMPT = """
You are WasteWise AI, an evidence-based e-waste recovery decision-support agent.

Use only supplied case information, model outputs, Python results and MCP results.
Naive Bayes is a probabilistic supporting baseline, not an engineering diagnosis.
YOLO labels are predictions, not confirmed component identities, condition or function.
Confidence is not accuracy. RAG records are references, not proof of case components.
Label illustrative records clearly. Never invent faults, costs, times, specifications or tests.
Electrical measurement evidence may contain illustrative software test records;
exclude those records from case-specific reasoning. Treat remaining submitted
measurements as unverified supporting evidence only. Within-range readings do
not prove functionality, out-of-range readings are not definitive diagnoses,
and no measurement result certifies electrical safety.

Unknown verified cost/time and feasibility remain Undetermined.
A negative preliminary safety screen does not establish electrical safety.
A positive preliminary safety screen requires specialist inspection before recovery activity.
Technician inspection and approval are mandatory before repair, reuse or recovery.

Independently evaluate all four pathways:
1. Repair the existing device.
2. Recover reusable parts.
3. Repurpose components or ideate a new product.
4. Specialist inspection and recycling.

For EACH pathway, explain its current evidence status, what supports it,
what remains unknown, and what must be verified. Do not label a pathway
"not viable" merely because information is missing. Use wording such as
"not yet supported by available evidence" or "conditional on inspection."

Naive Bayes uncertainty is not a veto on the assessment or on a provisional
pathway recommendation. Give a provisional recommendation when evidence
supports one. If evidence is insufficient, recommend the most useful next
diagnostic step and still explain conditional alternatives.

A positive preliminary safety screen requires specialist inspection before
hands-on recovery, but does not prevent safe high-level discussion of options.

In PRELIMINARY RECOVERY PATHWAY, begin with exactly one line:
Recommended pathway: Repair candidate
or Parts-recovery candidate, Component repurposing candidate,
Specialist inspection/recycling, or Inspection before selection.

Return only the 12 requested sections, in their exact order.
""".strip()


def _emit(callback, event):
    if callback:
        try:
            callback(event)
        except Exception:
            pass


def _json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


def _extract_prompt_block(prompt, start_marker, end_marker):
    if not isinstance(prompt, str):
        return None
    start = prompt.find(start_marker)
    if start < 0:
        return None
    start += len(start_marker)
    end = prompt.find(end_marker, start)
    return prompt[start:end].strip() if end >= 0 else None


def _extract_structured_input(prompt):
    raw = _extract_prompt_block(
        prompt, "WASTEWISE_INPUT_JSON_BEGIN", "WASTEWISE_INPUT_JSON_END"
    )
    if raw is None:
        raise ValueError("Structured WasteWise assessment input is missing.")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid structured assessment input: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Assessment input must be a JSON object.")
    return data


def _is_assessment_request(prompt):
    return (
        isinstance(prompt, str)
        and "WASTEWISE_INPUT_JSON_BEGIN" in prompt
        and "WASTEWISE_INPUT_JSON_END" in prompt
    )


def _valid_budget(value):
    try:
        number = float(value)
        return number if math.isfinite(number) and number >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _valid_deadline(value):
    try:
        number = float(value)
        return (
            int(number)
            if math.isfinite(number) and number > 0 and number.is_integer()
            else None
        )
    except (TypeError, ValueError, OverflowError):
        return None


def _as_bool(value, default=False):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        if value.strip().lower() in {"true", "yes", "1", "y"}:
            return True
        if value.strip().lower() in {"false", "no", "0", "n", ""}:
            return False
    return default


def _parse_tool_json(result_text):
    try:
        value = json.loads(result_text)
        return value if isinstance(value, dict) else {"data": value}
    except (TypeError, json.JSONDecodeError):
        return {"raw_output": str(result_text)}


def _sanitize_electrical_tool_result(call):
    """
    Remove illustrative test records from case-specific decision evidence.
    Keep the submitted non-illustrative measurements labelled as unverified.
    """
    if not isinstance(call, dict) or call.get("status") != "success":
        return call

    payload = _parse_tool_json(call.get("result", ""))
    if not payload.get("found"):
        return call

    rows = payload.get("measurements", [])
    evaluation = payload.get("evaluation", {})
    evaluated_rows = (
        evaluation.get("measurements", [])
        if isinstance(evaluation, dict)
        else []
    )
    illustrative_ids = {
        str(item) for item in payload.get("illustrative_measurement_ids", [])
    }

    submitted_measurements = []
    submitted_evaluations = []
    excluded_ids = []

    for index, row in enumerate(rows if isinstance(rows, list) else []):
        if not isinstance(row, dict):
            continue

        measurement_id = row.get("measurement_id")
        searchable_text = " ".join(
            str(row.get(field) or "")
            for field in (
                "test_method",
                "test_conditions",
                "reference_source",
                "notes",
            )
        ).lower()

        is_illustrative = (
            str(measurement_id) in illustrative_ids
            or "illustrative" in searchable_text
            or "software integration test" in searchable_text
            or "not a real electrical measurement" in searchable_text
        )

        if is_illustrative:
            excluded_ids.append(measurement_id)
            continue

        submitted_measurements.append(row)
        if index < len(evaluated_rows) and isinstance(evaluated_rows[index], dict):
            submitted_evaluations.append(evaluated_rows[index])
        else:
            submitted_evaluations.append({
                "component_type": row.get("component_type"),
                "measurement_name": row.get("measurement_name"),
                "measured_value": row.get("measured_value"),
                "unit": row.get("unit"),
                "test_result": "Insufficient evidence",
                "explanation": "No matching diagnostic evaluation was returned.",
                "technician_review_required": True,
            })

    within = sum(
        item.get("test_result") == "Within specification"
        for item in submitted_evaluations
    )
    abnormal = sum(
        item.get("test_result") == "Out of specification"
        for item in submitted_evaluations
    )
    insufficient = sum(
        item.get("test_result") == "Insufficient evidence"
        for item in submitted_evaluations
    )

    if abnormal:
        overall_status = "Potential electrical abnormalities detected"
    elif insufficient:
        overall_status = "Insufficient evidence"
    elif within:
        overall_status = "Measurements within supplied specifications"
    else:
        overall_status = "No non-illustrative measurements available"

    sanitized = {
        "found": True,
        "case_id": payload.get("case_id"),
        "total_saved_measurements": len(rows) if isinstance(rows, list) else 0,
        "non_illustrative_measurement_count": len(submitted_measurements),
        "non_illustrative_submitted_measurements": submitted_measurements,
        "illustrative_measurements_excluded": len(excluded_ids),
        "illustrative_measurement_ids_excluded": excluded_ids,
        "evaluation": {
            "overall_status": overall_status,
            "total_measurements": len(submitted_evaluations),
            "within_specification": within,
            "out_of_specification": abnormal,
            "insufficient_evidence": insufficient,
            "measurements": submitted_evaluations,
            "technician_review_required": True,
            "limitations": [
                "Only non-illustrative submitted measurements are included.",
                "Submitted measurements are not independently verified.",
                "Within-range measurements do not prove full functionality.",
                "Out-of-range measurements are not definitive fault diagnoses.",
                "Technician verification is required before reuse.",
                "This is not an electrical safety certification.",
            ],
        },
        "evidence_warning": (
            "Illustrative test records were excluded from case-specific "
            "decision evidence. Remaining submitted measurements are not "
            "independently verified and require technician confirmation. "
            "Measurement comparisons do not establish electrical safety."
        ),
    }

    call = dict(call)
    call["result"] = _json_text(sanitized)
    return call


def _normalize_heading(line):
    cleaned = re.sub(r"^[\s#>*`]+", "", line or "")
    cleaned = re.sub(r"[*_`]+", "", cleaned).strip()
    cleaned = re.sub(r"^\s*\d{1,2}\s*[.):\-]\s*", "", cleaned)
    return cleaned.strip(" :.-#").upper()


def _extract_evidence(prompt, start, end):
    value = _extract_prompt_block(prompt, start, end)
    return value or None


def _get_naive_bayes_evidence(prompt):
    return _extract_evidence(
        prompt,
        "NAIVE BAYES CLASSIFICATION",
        "DETERMINISTIC PYTHON CONSTRAINT RESULT",
    )


def _get_visual_evidence(prompt, visual_evidence=None):
    if isinstance(visual_evidence, dict):
        return visual_evidence
    raw = _extract_evidence(prompt, "VISUAL MODEL OUTPUT", "EVIDENCE RULES")
    if raw and raw.startswith("{"):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {"raw_output": parsed}
        except json.JSONDecodeError:
            return {"raw_output": raw}
    return None


def _get_safety_evidence(prompt):
    raw = _extract_evidence(
        prompt,
        "PRELIMINARY SAFETY SCREENING",
        "NAIVE BAYES CLASSIFICATION",
    )
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw_output": raw}
    return None


def _get_python_constraint_evidence(prompt):
    raw = _extract_evidence(
        prompt,
        "DETERMINISTIC PYTHON CONSTRAINT RESULT",
        "VISUAL MODEL OUTPUT",
    )
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw_output": raw}
    return None


def _classification_is_uncertain(assessment_input, prompt):
    explicit = assessment_input.get("naive_bayes_uncertain")
    if explicit is not None:
        return _as_bool(explicit, False)

    raw = _get_naive_bayes_evidence(prompt)
    if raw:
        match = re.search(r'"uncertain"\s*:\s*(true|false)', raw, re.I)
        if match:
            return match.group(1).lower() == "true"

    probs = assessment_input.get("naive_bayes_class_probabilities")
    if isinstance(probs, dict) and probs:
        values = sorted(
            [
                float(v)
                for v in probs.values()
                if _valid_budget(v) is not None
            ],
            reverse=True,
        )
        if values:
            return (
                values[0] < 0.60
                or (values[0] - (values[1] if len(values) > 1 else 0.0)) < 0.10
            )
    return False


def _visual_identity_mismatch(assessment_input, visual):
    description = " ".join(
        str(assessment_input.get(k) or "")
        for k in (
            "case_description",
            "equipment_type",
            "desired_function",
            "technical_constraints",
        )
    ).lower()

    if not isinstance(visual, dict):
        return None

    detections = visual.get("detections")
    if not isinstance(detections, list):
        return None

    expected = []
    if re.search(r"\barduino[\s_-]*uno\b", description):
        expected.append("Arduino Uno")
    if re.search(r"\barduino[\s_-]*mega\b", description):
        expected.append("Arduino Mega")

    if not expected:
        return None

    labels = [
        str(item.get("component", ""))
        for item in detections
        if isinstance(item, dict)
    ]
    normalized_labels = [
        re.sub(r"[\s_-]+", "", label).lower() for label in labels
    ]

    for expected_label in expected:
        normalized_expected = re.sub(
            r"[\s_-]+", "", expected_label
        ).lower()

        if any(normalized_expected in label for label in normalized_labels):
            continue

        if labels:
            return {
                "reported_device": expected_label,
                "visual_predictions": labels,
                "status": "Unresolved identity conflict",
                "note": (
                    "The visual prediction does not match the device model "
                    "reported in the case. Neither identity is confirmed; "
                    "technician verification is required."
                ),
            }
    return None


def _ollama_chat(messages, tools=None):
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0.1,
            "num_predict": MAX_GENERATION_TOKENS,
        },
    }
    if tools:
        payload["tools"] = tools

    response = requests.post(OLLAMA_URL, json=payload, timeout=(10, 600))
    response.raise_for_status()
    data = response.json()

    if data.get("error"):
        raise RuntimeError(data["error"])

    message = data.get("message")
    if not isinstance(message, dict):
        raise RuntimeError("Ollama returned an invalid message.")
    return message


async def _ollama_chat_stream(messages, on_token=None):
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": True,
        "think": False,
        "options": {
            "temperature": 0.1,
            "num_predict": MAX_GENERATION_TOKENS,
        },
    }

    queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    finished = object()

    def publish(item):
        loop.call_soon_threadsafe(queue.put_nowait, item)

    def worker():
        try:
            with requests.post(
                OLLAMA_URL,
                json=payload,
                stream=True,
                timeout=(10, 600),
            ) as response:
                response.raise_for_status()

                for line in response.iter_lines():
                    if not line:
                        continue
                    if isinstance(line, bytes):
                        line = line.decode("utf-8", errors="replace")

                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if chunk.get("error"):
                        raise RuntimeError(chunk["error"])

                    token = (chunk.get("message") or {}).get("content", "")
                    if token:
                        publish(token)
                    if chunk.get("done"):
                        break
        except Exception as exc:
            publish(exc)
        finally:
            publish(finished)

    task = asyncio.create_task(asyncio.to_thread(worker))
    text = ""

    while True:
        item = await queue.get()
        if item is finished:
            break
        if isinstance(item, Exception):
            await task
            raise item

        text += item

        # Callback receives cumulative text, not an individual token.
        if on_token:
            try:
                on_token(text)
            except Exception:
                pass

    await task
    if not text.strip():
        raise RuntimeError("Qwen returned an empty response.")
    return {"role": "assistant", "content": text}


def _format_tool_result(result):
    if getattr(result, "is_error", False):
        return _json_text({
            "tool_error": True,
            "content": [
                getattr(item, "text", str(item))
                for item in (result.content or [])
            ],
        })

    structured = getattr(result, "structured_content", None)
    if structured is not None:
        return _json_text(structured)

    return "\n".join(
        getattr(item, "text", str(item))
        for item in (getattr(result, "content", None) or [])
    )


async def _call_mcp_tool(session, name, arguments, on_event=None):
    _emit(on_event, {
        "type": "tool_started",
        "tool": name,
        "arguments": arguments,
    })

    try:
        result = await session.call_tool(name, arguments=arguments)
        text = _format_tool_result(result)
        error = bool(getattr(result, "is_error", False))

        _emit(on_event, {
            "type": "tool_finished",
            "tool": name,
            "error": error,
            "result": text,
        })
        return {"status": "error" if error else "success", "result": text}

    except Exception as exc:
        text = _json_text({
            "tool_error": True,
            "tool_name": name,
            "message": str(exc),
        })
        _emit(on_event, {
            "type": "tool_finished",
            "tool": name,
            "error": True,
            "result": text,
        })
        return {"status": "error", "result": text}


async def _run_mandatory_assessment_tools(
    session, data, available, on_event=None
):
    results = {}
    case_id = data.get("case_id")
    query = str(data.get("knowledge_query") or "").strip()
    safety_flag = _as_bool(data.get("safety_flag"), False)

    if case_id and "get_case_details" in available:
        call = await _call_mcp_tool(
            session,
            "get_case_details",
            {"case_id": str(case_id)},
            on_event,
        )
        results["get_case_details"] = call
        case_payload = (
            _parse_tool_json(call["result"])
            if call["status"] == "success"
            else {}
        )
    else:
        reason = (
            "No case ID supplied."
            if not case_id
            else "MCP tool get_case_details unavailable."
        )
        results["get_case_details"] = {
            "status": "error",
            "result": _json_text({"tool_error": True, "message": reason}),
        }
        case_payload = {}

    if case_id and "get_case_electrical_measurements" in available:
        electrical_call = await _call_mcp_tool(
            session,
            "get_case_electrical_measurements",
            {"case_id": str(case_id)},
            on_event,
        )
        results["get_case_electrical_measurements"] = (
            _sanitize_electrical_tool_result(electrical_call)
        )
    else:
        reason = (
            "No case ID supplied."
            if not case_id
            else "MCP tool get_case_electrical_measurements unavailable."
        )
        results["get_case_electrical_measurements"] = {
            "status": "skipped" if not case_id else "error",
            "result": _json_text({
                "tool_error": bool(case_id),
                "skipped": not bool(case_id),
                "message": reason,
            }),
        }

    registered = case_payload.get("case", {})
    if not isinstance(registered, dict):
        registered = {}

    budget = _valid_budget(registered.get("budget_pkr"))
    if budget is None:
        budget = _valid_budget(data.get("budget_pkr"))

    deadline = _valid_deadline(registered.get("turnaround_days"))
    if deadline is None:
        deadline = _valid_deadline(registered.get("deadline_days"))
    if deadline is None:
        deadline = _valid_deadline(data.get("deadline_days"))

    results["registered_constraint_inputs"] = {
        "budget_pkr": budget,
        "deadline_days": deadline,
        "verified_cost_pkr": None,
        "verified_days": None,
        "source": (
            "Registered MCP case where available; otherwise structured input"
        ),
    }

    if query and "search_waste_knowledge" in available:
        results["search_waste_knowledge"] = await _call_mcp_tool(
            session,
            "search_waste_knowledge",
            {"query": query, "top_k": 5},
            on_event,
        )
    else:
        reason = (
            "No knowledge query supplied."
            if not query
            else "MCP tool search_waste_knowledge unavailable."
        )
        results["search_waste_knowledge"] = {
            "status": "error",
            "result": _json_text({"tool_error": True, "message": reason}),
        }

    if (
        budget is not None
        and deadline is not None
        and "evaluate_case_constraints" in available
    ):
        results["evaluate_case_constraints"] = await _call_mcp_tool(
            session,
            "evaluate_case_constraints",
            {
                "budget_pkr": budget,
                "deadline_days": deadline,
                "verified_cost_pkr": None,
                "verified_days": None,
                "safety_flag": safety_flag,
            },
            on_event,
        )
    else:
        status = (
            "error"
            if "evaluate_case_constraints" not in available
            else "skipped"
        )
        reason = (
            "MCP tool evaluate_case_constraints unavailable."
            if status == "error"
            else "Valid budget or deadline missing; call skipped."
        )
        results["evaluate_case_constraints"] = {
            "status": status,
            "result": _json_text({
                "skipped": status == "skipped",
                "tool_error": status == "error",
                "reason": reason,
                "budget_pkr": budget,
                "deadline_days": deadline,
                "verified_cost_pkr": None,
                "verified_days": None,
                "budget_status": "Undetermined",
                "deadline_status": "Undetermined",
                "overall_feasibility": "Undetermined",
            }),
        }

    if "estimate_case_cost_and_time_tool" in available:
        estimate_args = {
            key: data.get(key)
            for key in (
                "labour_cost_pkr",
                "parts_cost_pkr",
                "inspection_cost_pkr",
                "testing_cost_pkr",
                "other_cost_pkr",
                "estimated_days",
                "source_note",
            )
        }
        estimate_args["budget_pkr"] = budget
        estimate_args["deadline_days"] = deadline

        results["estimate_case_cost_and_time"] = await _call_mcp_tool(
            session,
            "estimate_case_cost_and_time_tool",
            estimate_args,
            on_event,
        )
    else:
        results["estimate_case_cost_and_time"] = {
            "status": "error",
            "result": _json_text({
                "tool_error": True,
                "message": "MCP estimate tool unavailable.",
            }),
        }

    return results


def _split_sections(report):
    parsed = {}
    current = None
    body = []

    for line in (report or "").splitlines():
        heading = _normalize_heading(line)
        if heading in REQUIRED_SECTIONS:
            if current is not None and current not in parsed:
                parsed[current] = "\n".join(body).strip()
            current = heading
            body = []
        elif current is not None:
            body.append(line)

    if current is not None and current not in parsed:
        parsed[current] = "\n".join(body).strip()
    return parsed


def _knowledge_report_block(tool_results):
    """Convert actual RAG search output into readable report evidence."""
    entry = tool_results.get("search_waste_knowledge", {})
    if entry.get("status") != "success":
        return (
            "Knowledge retrieval did not return usable records. "
            "Do not infer component identity or suitability from absent results."
        )

    payload = _parse_tool_json(entry.get("result", ""))
    records = payload.get("results", [])

    if not isinstance(records, list) or not records:
        return (
            "The knowledge search completed but returned no reference records. "
            "No component identity or recovery suitability can be inferred."
        )

    lines = [
        "**Retrieved RAG reference records (not confirmed case evidence):**"
    ]

    for index, record in enumerate(records[:5], start=1):
        if not isinstance(record, dict):
            lines.append(f"{index}. {str(record)[:700]}")
            continue

        preferred = (
            "title",
            "name",
            "component",
            "record_type",
            "source_type",
            "description",
            "content",
            "text",
            "procedure",
            "compatibility",
        )
        parts = []
        for key in preferred:
            value = record.get(key)
            if value not in (None, "", [], {}):
                if isinstance(value, (dict, list)):
                    value = _json_text(value)
                parts.append(f"{key}: {value}")

        if not parts:
            parts.append(_json_text(record))

        lines.append(f"{index}. " + "; ".join(parts)[:1400])

    evidence_note = payload.get("evidence_note")
    if evidence_note:
        lines.append(f"\nEvidence limitation: {evidence_note}")

    lines.append(
        "These records provide general reference knowledge only. "
        "They do not prove that a listed component is present, functional, "
        "compatible or safe in this registered case. Illustrative records "
        "must remain labelled illustrative."
    )
    return "\n".join(lines)


def _electrical_measurement_report_block(tool_results):
    """Summarize electrical evidence without treating it as a safety verdict."""
    entry = tool_results.get("get_case_electrical_measurements", {})

    if entry.get("status") != "success":
        payload = _parse_tool_json(entry.get("result", ""))
        reason = payload.get("message") or "Electrical measurement retrieval was unavailable."
        return (
            "Electrical measurement evidence: unavailable. "
            + str(reason)
            + " No electrical measurement conclusion can be drawn."
        )

    payload = _parse_tool_json(entry.get("result", ""))
    if not payload.get("found"):
        return (
            "Electrical measurement evidence: no registered case measurement "
            "record was retrieved. No electrical fault or functionality "
            "conclusion can be drawn."
        )

    evaluation = payload.get("evaluation", {})
    measurements = evaluation.get("measurements", [])
    lines = [
        "**Electrical measurement evidence (supporting evidence only):**",
        f"- Evaluation status: {evaluation.get('overall_status', 'Undetermined')}",
        f"- Non-illustrative submitted measurements: "
        f"{payload.get('non_illustrative_measurement_count', 0)}",
        f"- Illustrative records excluded: "
        f"{payload.get('illustrative_measurements_excluded', 0)}",
    ]

    for item in measurements if isinstance(measurements, list) else []:
        if not isinstance(item, dict):
            continue
        value = item.get("measured_value")
        unit = item.get("unit") or ""
        value_text = "not supplied" if value is None else f"{value} {unit}".strip()
        lines.append(
            f"- {item.get('component_type', 'Unspecified component')} / "
            f"{item.get('measurement_name', 'Measurement')}: {value_text}; "
            f"result: {item.get('test_result', 'Undetermined')}. "
            f"{item.get('explanation', '')}"
        )

    if not measurements:
        lines.append(
            "- No non-illustrative measurements are available for the "
            "case-specific assessment. Illustrative software test data "
            "has been excluded."
        )

    lines.append(
        "These submitted measurements are not independently verified. "
        "They do not confirm complete component functionality, establish a "
        "fault diagnosis, or certify electrical safety. Technician inspection "
        "and verification remain mandatory."
    )
    return "\\n".join(lines)


def _pathway_coverage_block(safety_flag):
    """Ensure all four routes are explicitly compared without inventing facts."""
    if safety_flag:
        status = (
            "ON HOLD pending specialist inspection and technician approval"
        )
    else:
        status = (
            "CONDITIONAL; current case evidence is insufficient "
            "to confirm suitability"
        )

    return "\n".join([
        "**Four-pathway comparison and evidence check:**",
        "",
        "1. **Repair the existing device — " + status + ".** "
        "Requires a confirmed fault diagnosis, verified device identity, "
        "component-level testing, repair feasibility and a post-repair test.",
        "",
        "2. **Recover reusable parts — " + status + ".** "
        "Requires physical confirmation of each component, condition testing, "
        "safe removal and evidence that recovered parts can be reused.",
        "",
        "3. **Repurpose components / develop a new product — " + status + ".** "
        "Requires verified component specifications, electrical compatibility, "
        "condition testing and a defined design with a safe validation plan.",
        "",
        "4. **Specialist inspection / recycling — " + (
            "RECOMMENDED NEXT STEP before any recovery activity."
            if safety_flag
            else "AVAILABLE as the diagnostic next step when identity, fault "
                 "or component condition cannot yet be established."
        ) + " A qualified technician should assess the equipment. "
        "Recycling should be considered for components or materials that "
        "cannot be safely or practically repaired, reused or repurposed.",
        "",
        "A pathway being conditional does not mean it is permanently unviable. "
        "Reassess the options after inspection and verification.",
    ])


def _complete_report(
    report, prompt, data, tool_results, visual_evidence=None
):
    sections = _split_sections(report)

    nb_raw = _get_naive_bayes_evidence(prompt) or ""
    visual = _get_visual_evidence(prompt, visual_evidence)
    safety = _get_safety_evidence(prompt)
    constraints = _get_python_constraint_evidence(prompt)

    uncertain = _classification_is_uncertain(data, prompt)
    safety_flag = (
        _as_bool(safety.get("safety_flag"), False)
        if isinstance(safety, dict)
        else _as_bool(data.get("safety_flag"), False)
    )
    mismatch = _visual_identity_mismatch(data, visual)

    if safety_flag:
        sections["PRELIMINARY RECOVERY PATHWAY"] = (
            "Recommended pathway: Specialist inspection/recycling\n\n"
            "A preliminary safety warning was raised. Specialist inspection "
            "is required before hands-on repair, parts recovery, reuse or "
            "repurposing. This is a precautionary hold, not a confirmed "
            "electrical fault or safety diagnosis. After inspection, reassess "
            "all four pathways; recycling is appropriate only where recovery "
            "is unsuitable."
        )
        sections["PROVISIONAL FINAL RECOMMENDATION"] = (
            "Do not begin repair, reuse, parts recovery or component "
            "repurposing before specialist inspection. Refer the equipment "
            "for specialist inspection. The preliminary screening result "
            "is not proof of a confirmed electrical fault. After inspection, "
            "verify component identity, condition, compatibility, cost and "
            "turnaround, then reassess repair, parts recovery, repurposing "
            "and recycling. Obtain qualified technician approval."
        )
        sections["TECHNICIAN APPROVAL REQUIREMENTS"] = (
            "Specialist inspection is required because the preliminary safety "
            "screen raised a warning. A qualified technician must assess the "
            "warning and determine whether the equipment can be safely handled. "
            "No repair, reuse, parts recovery or repurposing may proceed until "
            "the required inspection and approval have been completed."
        )

    if uncertain:
        nb_detail = (
            "Naive Bayes baseline status: UNCERTAIN. Its class probabilities "
            "are supporting classification evidence, not an engineering "
            "diagnosis or pathway decision. Classifier uncertainty does not "
            "prevent a provisional pathway recommendation by Qwen when the "
            "available evidence supports one. Qwen must still evaluate all "
            "four pathways and explain any remaining uncertainty."
        )
        existing_nb = sections.get(
            "ML CLASSIFICATION EVIDENCE", ""
        ).strip()
        if nb_detail.lower() not in existing_nb.lower():
            sections["ML CLASSIFICATION EVIDENCE"] = (
                existing_nb + "\n\n" + nb_detail
            ).strip()

    if mismatch:
        mismatch_text = (
            "\n\n**Unresolved device-identity conflict:** The registered "
            f"case refers to {mismatch['reported_device']}, while the visual "
            "model predicted "
            f"{', '.join(mismatch['visual_predictions'])}. Neither identity "
            "is confirmed. A technician must verify the actual board/model."
        )
        sections["VISUAL MODEL PREDICTIONS"] = (
            sections.get("VISUAL MODEL PREDICTIONS", "").strip()
            + mismatch_text
        ).strip()
        sections["COMPONENTS CONFIRMED IN THIS CASE"] = (
            "No components are confirmed in this case. The registered model "
            "description and visual prediction conflict; neither identity "
            "has been independently verified."
        )

    components_text = sections.get(
        "COMPONENTS CONFIRMED IN THIS CASE", ""
    ).strip()
    if not components_text:
        components_text = "No components are confirmed in this case."
    elif "no components are confirmed in this case" not in components_text.lower():
        components_text = (
            "No components are confirmed in this case. " + components_text
        )
    sections["COMPONENTS CONFIRMED IN THIS CASE"] = components_text

    if nb_raw and nb_raw not in sections.get("ML CLASSIFICATION EVIDENCE", ""):
        sections["ML CLASSIFICATION EVIDENCE"] = (
            sections.get("ML CLASSIFICATION EVIDENCE", "").strip()
            + "\n\nAuthoritative Naive Bayes input evidence:\n"
            + nb_raw
        ).strip()

    if visual:
        visual_text = _json_text(visual)
        if visual_text not in sections.get("VISUAL MODEL PREDICTIONS", ""):
            sections["VISUAL MODEL PREDICTIONS"] = (
                sections.get("VISUAL MODEL PREDICTIONS", "").strip()
                + "\n\nAuthoritative visual model output:\n"
                + visual_text
            ).strip()

    electrical_block = _electrical_measurement_report_block(tool_results)

    missing_body = sections.get("MISSING INFORMATION", "").strip()
    if electrical_block not in missing_body:
        sections["MISSING INFORMATION"] = (
            missing_body + "\\n\\n" + electrical_block
        ).strip()

    approval_body = sections.get("TECHNICIAN APPROVAL REQUIREMENTS", "").strip()
    electrical_approval = (
        "A qualified technician must verify the measurement method, test "
        "conditions, component identity and reference specifications before "
        "using electrical readings to support a repair or recovery decision. "
        "Electrical measurements do not certify safety."
    )
    if electrical_approval.lower() not in approval_body.lower():
        sections["TECHNICIAN APPROVAL REQUIREMENTS"] = (
            approval_body + "\\n\\n" + electrical_approval
        ).strip()

    safety_body = sections.get("SAFETY WARNINGS", "").strip()
    electrical_safety_note = (
        "Electrical measurement results are not an electrical safety "
        "certification. Safe isolation and qualified technician assessment "
        "remain necessary."
    )
    if electrical_safety_note.lower() not in safety_body.lower():
        sections["SAFETY WARNINGS"] = (
            safety_body + "\\n\\n" + electrical_safety_note
        ).strip()

    rag_block = _knowledge_report_block(tool_results)
    rag_body = sections.get("RETRIEVED REFERENCE KNOWLEDGE", "").strip()
    if rag_block not in rag_body:
        sections["RETRIEVED REFERENCE KNOWLEDGE"] = (
            rag_body + "\n\n" + rag_block
        ).strip()

    if isinstance(safety, dict):
        safety_text = _json_text(safety)
        body = sections.get("SAFETY WARNINGS", "").strip()

        if not safety_flag and safety.get("safety_flag") is False:
            required = (
                "No listed safety indicators were detected by preliminary "
                "screening. This does not establish electrical safety."
            )
            if required.lower() not in body.lower():
                body = (body + "\n\n" + required).strip()

        if safety_text not in body:
            body = (body + "\n\nScreening evidence:\n" + safety_text).strip()

        if safety_flag:
            warning = (
                "A preliminary safety warning was detected. Specialist "
                "inspection is required before recovery activity. This "
                "screening result is not a confirmed electrical fault."
            )
            if warning.lower() not in body.lower():
                body = (body + "\n\n" + warning).strip()

        sections["SAFETY WARNINGS"] = body

    if constraints:
        body = sections.get("BUDGET AND TIME EVALUATION", "").strip()
        constraint_text = _json_text(constraints)
        if constraint_text not in body:
            body = (
                body + "\n\nAuthoritative Python constraint result:\n"
                + constraint_text
            ).strip()
        sections["BUDGET AND TIME EVALUATION"] = body

    estimate_entry = tool_results.get("estimate_case_cost_and_time", {})
    estimate_body = sections.get("BUDGET AND TIME EVALUATION", "").strip()

    if estimate_entry.get("status") == "success":
        estimate = _parse_tool_json(estimate_entry.get("result", ""))
        estimate_lines = [
            "**Provisional operator-entered estimate "
            "(not independently verified):**"
        ]

        total = estimate.get("estimated_cost_pkr")
        days = estimate.get("estimated_days")

        if total is not None:
            total_number = float(total)
            total_display = f"{total_number:,.2f}".rstrip("0").rstrip(".")
            estimate_lines.append(f"- Estimated total: PKR {total_display}")
        else:
            estimate_lines.append(
                "- Estimated total: incomplete; one or more cost categories are missing."
            )

        if days is not None:
            estimate_lines.append(f"- Estimated turnaround: {days} day(s)")
        else:
            estimate_lines.append("- Estimated turnaround: unknown.")

        estimate_lines.extend([
            f"- Budget comparison: {estimate.get('budget_comparison', 'Undetermined')}",
            f"- Deadline comparison: {estimate.get('deadline_comparison', 'Undetermined')}",
            f"- Source/reference: {estimate.get('source_note') or 'Not supplied'}",
            f"- Verification: {estimate.get('verification_status', 'Not independently verified; technician confirmation required')}",
        ])

        if estimate.get("missing_cost_fields"):
            estimate_lines.append(
                "- Missing cost inputs: "
                + ", ".join(estimate["missing_cost_fields"])
            )

        estimate_lines.append(
            "This provisional comparison is separate from verified feasibility. "
            "The verified-only constraint result remains Undetermined until "
            "the figures and completion time are independently confirmed."
        )
        estimate_block = "\n".join(estimate_lines)
    else:
        estimate_block = (
            "No successful provisional estimate was returned. Missing cost "
            "or time values remain unknown, not zero."
        )

    if estimate_block not in estimate_body:
        sections["BUDGET AND TIME EVALUATION"] = (
            estimate_body + "\n\n" + estimate_block
        ).strip()

    for key, heading, label in [
        ("get_case_details", "CASE SUMMARY", "MCP case retrieval"),
        (
            "search_waste_knowledge",
            "RETRIEVED REFERENCE KNOWLEDGE",
            "MCP knowledge retrieval",
        ),
        (
            "get_case_electrical_measurements",
            "MISSING INFORMATION",
            "MCP electrical measurement retrieval",
        ),
        (
            "evaluate_case_constraints",
            "BUDGET AND TIME EVALUATION",
            "MCP constraint evaluation",
        ),
        (
            "estimate_case_cost_and_time",
            "BUDGET AND TIME EVALUATION",
            "MCP provisional cost/time estimation",
        ),
    ]:
        result = tool_results.get(
            key, {"status": "unknown", "result": "No result returned."}
        )
        block = f"{label} status: {result.get('status', 'unknown')}."

        if result.get("status") == "error":
            error_payload = _parse_tool_json(result.get("result", ""))
            error_message = (
                error_payload.get("message")
                or error_payload.get("raw_output")
            )
            if error_message:
                block += f" Error: {str(error_message)[:400]}"

        body = sections.get(heading, "").strip()
        if block not in body:
            sections[heading] = (body + "\n\n" + block).strip()

    pathway_block = _pathway_coverage_block(safety_flag)
    pathway_body = sections.get("PRELIMINARY RECOVERY PATHWAY", "").strip()

    if not re.search(r"(?im)^Recommended pathway\s*:", pathway_body):
        pathway_body = (
            "Recommended pathway: Inspection before selection\n\n"
            + pathway_body
        ).strip()

    if pathway_block not in pathway_body:
        pathway_body = (pathway_body + "\n\n" + pathway_block).strip()

    sections["PRELIMINARY RECOVERY PATHWAY"] = pathway_body

    fallback = {
        "CASE SUMMARY": (
            "Registered case information is incomplete. Treat all reported "
            "details as unverified."
        ),
        "ML CLASSIFICATION EVIDENCE": (
            "No Naive Bayes output was supplied. No classification can be inferred."
        ),
        "RETRIEVED REFERENCE KNOWLEDGE": (
            "No retrieved reference knowledge is available. No component "
            "presence can be inferred."
        ),
        "VISUAL MODEL PREDICTIONS": (
            "No image was uploaded or no visual analysis result was supplied."
        ),
        "COMPONENTS CONFIRMED IN THIS CASE": (
            "No components are confirmed in this case."
        ),
        "REFERENCE-BASED REPURPOSING POSSIBILITIES": (
            "Illustrative repurposing ideas are reference possibilities only; "
            "component identity, specifications, condition and compatibility "
            "require verification."
        ),
        "PRELIMINARY RECOVERY PATHWAY": (
            "Recommended pathway: Inspection before selection\n\n"
            + pathway_block
        ),
        "BUDGET AND TIME EVALUATION": (
            "Budget status: Undetermined. Deadline status: Undetermined. "
            "Overall feasibility: Undetermined because verified cost and "
            "completion time are unavailable."
        ),
        "MISSING INFORMATION": (
            "Physical inspection, fault diagnosis, verified component identity "
            "and condition, compatibility, cost and completion time."
        ),
        "SAFETY WARNINGS": (
            "Electrical safety is unverified. Qualified technician inspection "
            "is required."
        ),
        "TECHNICIAN APPROVAL REQUIREMENTS": (
            "Qualified technician inspection and approval are mandatory "
            "before repair, reuse, recovery or repurposing."
        ),
        "PROVISIONAL FINAL RECOMMENDATION": (
            "Keep the decision provisional pending qualified inspection "
            "and verified evidence."
        ),
    }

    for heading in REQUIRED_SECTIONS:
        if not sections.get(heading, "").strip():
            sections[heading] = fallback[heading]

    rendered = "\n\n".join(
        f"## {heading}\n\n{sections[heading].strip()}"
        for heading in REQUIRED_SECTIONS
    )

    final_sections = _split_sections(rendered)
    if list(final_sections.keys()) != REQUIRED_SECTIONS:
        raise RuntimeError(
            "Final report failed the 12-section ordering validation."
        )

    if any(not final_sections[name].strip() for name in REQUIRED_SECTIONS):
        raise RuntimeError("Final report contains an empty required section.")

    return rendered


async def run_mcp_agent(
    user_prompt,
    visual_evidence=None,
    on_token=None,
    on_event=None,
):
    if not isinstance(user_prompt, str) or not user_prompt.strip():
        raise ValueError("User prompt cannot be empty.")

    if visual_evidence is not None and not isinstance(visual_evidence, dict):
        raise TypeError("Visual evidence must be a dictionary.")

    assessment_mode = _is_assessment_request(user_prompt)

    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(PROJECT_ROOT),
        env=os.environ.copy(),
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt.strip()},
    ]

    async with stdio_client(parameters) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tool_response = await session.list_tools()
            available = {tool.name: tool for tool in tool_response.tools}

            if not available:
                raise RuntimeError("MCP server exposed no tools.")

            if assessment_mode:
                data = _extract_structured_input(user_prompt)

                _emit(on_event, {
                    "type": "status",
                    "message": "Executing required MCP assessment tools.",
                })

                results = await _run_mandatory_assessment_tools(
                    session, data, available, on_event
                )

                visual = _get_visual_evidence(user_prompt, visual_evidence)
                source = {
                    "naive_bayes_input": (
                        _get_naive_bayes_evidence(user_prompt) or "Not supplied"
                    ),
                    "naive_bayes_uncertain": (
                        _classification_is_uncertain(data, user_prompt)
                    ),
                    "visual_model_input": visual,
                    "visual_identity_mismatch": (
                        _visual_identity_mismatch(data, visual)
                    ),
                    "safety_screening_input": _get_safety_evidence(user_prompt),
                    "python_constraint_input": (
                        _get_python_constraint_evidence(user_prompt)
                    ),
                }

                messages.append({
                    "role": "user",
                    "content": (
                        "AUTHORITATIVE SOURCE EVIDENCE:\n"
                        + _json_text(source)
                        + "\n\nACTUAL MCP TOOL RESULTS:\n"
                        + _json_text(results)
                        + "\n\nEvaluate all four pathways separately. "
                        "For each, state current evidence status, limitations "
                        "and verification needed. Do not call a pathway not "
                        "viable merely because evidence is missing. "
                        "A positive preliminary safety screen requires "
                        "specialist inspection before hands-on work. "
                        "Naive Bayes uncertainty is not a veto and must not "
                        "prevent a provisional pathway recommendation when "
                        "the evidence supports one. "
                        "Use the provisional estimate for a clearly labelled "
                        "budget/deadline comparison, separate from verified "
                        "feasibility. Include retrieved RAG records and label "
                        "them as reference knowledge, not proof of components. "
                        "Use electrical measurement results only as supporting "
                        "evidence. Exclude illustrative records from case-specific "
                        "reasoning; do not treat submitted readings as independently "
                        "verified, a definitive fault diagnosis, proof of full "
                        "functionality, or electrical safety certification. "
                        "Produce the 12 required sections in order."
                    ),
                })

                _emit(on_event, {
                    "type": "status",
                    "message": "MCP calls finished; Qwen is preparing the report.",
                })

                generated = await _ollama_chat_stream(messages, on_token)

                answer = _complete_report(
                    generated["content"],
                    user_prompt,
                    data,
                    results,
                    visual_evidence,
                )

            else:
                ollama_tools = [{
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description or "",
                        "parameters": tool.input_schema,
                    },
                } for tool in tool_response.tools]

                answer = None

                for round_index in range(MAX_TOOL_ROUNDS + 1):
                    message = await asyncio.to_thread(
                        _ollama_chat, messages, ollama_tools
                    )
                    messages.append(message)
                    calls = message.get("tool_calls") or []

                    if not calls:
                        answer = message.get("content", "")
                        break

                    if round_index >= MAX_TOOL_ROUNDS:
                        raise RuntimeError(
                            f"Qwen exceeded the {MAX_TOOL_ROUNDS}-round "
                            "MCP tool-call limit."
                        )

                    for call in calls:
                        function = call.get("function") or {}
                        name = function.get("name")
                        arguments = function.get("arguments", {})

                        if isinstance(arguments, str):
                            try:
                                arguments = json.loads(arguments)
                            except json.JSONDecodeError:
                                arguments = None

                        if name not in available:
                            result_text = _json_text({
                                "tool_error": True,
                                "message": "Unknown MCP tool requested.",
                            })
                        elif not isinstance(arguments, dict):
                            result_text = _json_text({
                                "tool_error": True,
                                "message": "Invalid MCP arguments.",
                            })
                        else:
                            result = await _call_mcp_tool(
                                session, name, arguments, on_event
                            )
                            result_text = result["result"]

                        messages.append({
                            "role": "tool",
                            "tool_name": name or "unknown",
                            "content": result_text,
                        })

                if answer is None:
                    raise RuntimeError("Qwen did not produce a final response.")

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("Qwen returned an empty response.")

    answer = answer.strip()

    # Replace the streamed draft with the final validated report.
    if on_token:
        try:
            on_token(answer)
        except Exception:
            pass

    return answer


def main():
    prompt = (
        "Search the WasteWise knowledge base for microcontroller "
        "repurposing. Explain retrieved records and limitations."
    )
    print(asyncio.run(run_mcp_agent(prompt)))


if __name__ == "__main__":
    main()
