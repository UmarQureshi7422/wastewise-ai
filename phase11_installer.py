from pathlib import Path
import re, shutil, sys

ROOT = Path.cwd()

def read(rel):
    p=ROOT/rel
    if not p.exists(): raise FileNotFoundError(rel)
    return p.read_text(encoding='utf-8')

def write(rel, text):
    p=ROOT/rel
    backup=p.with_suffix(p.suffix+'.phase11.bak')
    if p.exists() and not backup.exists(): shutil.copy2(p, backup)
    p.write_text(text, encoding='utf-8')

# 1) Deterministic, evidence-transparent estimator.
cost_code = '''"""Transparent, input-driven cost and turnaround estimation for WasteWise AI."""
from math import isfinite

COST_FIELDS = (
    "labour_cost_pkr",
    "parts_cost_pkr",
    "inspection_cost_pkr",
    "testing_cost_pkr",
    "other_cost_pkr",
)


def _amount(value, name):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a non-negative number.")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a non-negative number.") from exc
    if not isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return round(number, 2)


def estimate_case_cost_and_time(
    labour_cost_pkr=None,
    parts_cost_pkr=None,
    inspection_cost_pkr=None,
    testing_cost_pkr=None,
    other_cost_pkr=None,
    estimated_days=None,
    source_note=None,
    budget_pkr=None,
    deadline_days=None,
):
    """Sum explicitly supplied cost categories; never infer missing values."""
    supplied = {
        "labour_cost_pkr": _amount(labour_cost_pkr, "Labour cost"),
        "parts_cost_pkr": _amount(parts_cost_pkr, "Parts cost"),
        "inspection_cost_pkr": _amount(inspection_cost_pkr, "Inspection cost"),
        "testing_cost_pkr": _amount(testing_cost_pkr, "Testing cost"),
        "other_cost_pkr": _amount(other_cost_pkr, "Other cost"),
    }
    missing = [key for key, value in supplied.items() if value is None]
    days = None
    if estimated_days not in (None, ""):
        if isinstance(estimated_days, bool):
            raise ValueError("Estimated days must be a positive whole number.")
        try:
            raw_days = float(estimated_days)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Estimated days must be a positive whole number.") from exc
        if not isfinite(raw_days) or raw_days <= 0 or not raw_days.is_integer():
            raise ValueError("Estimated days must be a positive whole number.")
        days = int(raw_days)
    total = round(sum(supplied.values()), 2) if not missing else None

    budget = _amount(budget_pkr, "Budget") if budget_pkr not in (None, "") else None
    deadline = None
    if deadline_days not in (None, ""):
        try:
            raw_deadline = float(deadline_days)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Deadline must be a positive whole number.") from exc
        if not isfinite(raw_deadline) or raw_deadline <= 0 or not raw_deadline.is_integer():
            raise ValueError("Deadline must be a positive whole number.")
        deadline = int(raw_deadline)

    return {
        "status": "complete" if total is not None and days is not None else "incomplete",
        "estimate_type": "Provisional operator-entered estimate",
        "cost_breakdown_pkr": supplied,
        "missing_cost_fields": missing,
        "estimated_cost_pkr": total,
        "estimated_days": days,
        "budget_comparison": (
            "Undetermined" if total is None or budget is None
            else ("Provisional estimate within budget" if total <= budget else "Provisional estimate exceeds budget")
        ),
        "deadline_comparison": (
            "Undetermined" if days is None or deadline is None
            else ("Provisional estimate within deadline" if days <= deadline else "Provisional estimate exceeds deadline")
        ),
        "source_note": str(source_note).strip() if source_note else None,
        "verification_status": "Not independently verified; technician confirmation required",
        "note": "A missing cost field is unknown, not zero. Enter 0 only when that category is explicitly confirmed to have no charge. This estimate is not a quotation or verified feasibility result.",
    }
'''
(ROOT/'backend').mkdir(exist_ok=True)
write('backend/cost_estimator.py', cost_code)

# 2) Add the fifth MCP tool without changing existing tools.
server = read('mcp_server/server.py')
if 'from backend.cost_estimator import estimate_case_cost_and_time' not in server:
    server = server.replace('from backend.constraint_evaluator import evaluate_constraints\n', 'from backend.constraint_evaluator import evaluate_constraints\nfrom backend.cost_estimator import estimate_case_cost_and_time\n')
if 'def estimate_case_cost_and_time_tool(' not in server:
    anchor='\n\nif __name__ == "__main__":\n'
    tool='''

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
'''
    if anchor not in server: raise RuntimeError('Could not locate MCP server insertion point.')
    server=server.replace(anchor, tool+anchor)
write('mcp_server/server.py', server)

# 3) Wire the mandatory assessment MCP orchestration and report evidence.
agent=read('agent/agent.py')
if 'estimate_case_cost_and_time' not in agent:
    old='''    return results


def _split_sections(report):'''
    new='''    if "estimate_case_cost_and_time_tool" in available:
        estimate_args = {
            key: data.get(key)
            for key in (
                "labour_cost_pkr", "parts_cost_pkr", "inspection_cost_pkr",
                "testing_cost_pkr", "other_cost_pkr", "estimated_days", "source_note",
            )
        }
        estimate_args["budget_pkr"] = budget
        estimate_args["deadline_days"] = deadline
        results["estimate_case_cost_and_time"] = await _call_mcp_tool(
            session, "estimate_case_cost_and_time_tool", estimate_args, on_event
        )
    else:
        results["estimate_case_cost_and_time"] = {
            "status": "error",
            "result": _json_text({"tool_error": True, "message": "MCP estimate tool unavailable."}),
        }

    return results


def _split_sections(report):'''
    if old not in agent: raise RuntimeError('Could not locate mandatory MCP tool return block in agent.py.')
    agent=agent.replace(old,new,1)
    old2='''        (\n            "evaluate_case_constraints",\n            "BUDGET AND TIME EVALUATION",\n            "MCP constraint evaluation",\n        ),\n    ]:'''
    new2='''        (\n            "evaluate_case_constraints",\n            "BUDGET AND TIME EVALUATION",\n            "MCP constraint evaluation",\n        ),\n        (\n            "estimate_case_cost_and_time",\n            "BUDGET AND TIME EVALUATION",\n            "MCP provisional cost/time estimation",\n        ),\n    ]:'''
    if old2 not in agent: raise RuntimeError('Could not locate MCP report evidence list in agent.py.')
    agent=agent.replace(old2,new2,1)
write('agent/agent.py', agent)

# 4) Add blank-by-default inputs and pass them as structured data; preserve existing page.
assessment=read('frontend/pages/assessment.py')
if 'Provisional Cost and Turnaround Estimate' not in assessment:
    anchor='''    if not st.button("Generate AI Assessment", type="primary", use_container_width=True):\n        return\n'''
    ui='''    st.subheader("Provisional Cost and Turnaround Estimate")
    st.caption("Enter documented/operator-supplied values only. Leave unknown fields blank; enter 0 only when a category is explicitly confirmed to have no charge. These are estimates, not verified quotations.")
    with st.expander("Enter cost and time inputs", expanded=True):
        estimate_col1, estimate_col2 = st.columns(2)
        with estimate_col1:
            labour_cost_text = st.text_input("Labour cost (PKR)", key="ww_labour_cost", placeholder="Leave blank if unknown")
            parts_cost_text = st.text_input("Parts/components cost (PKR)", key="ww_parts_cost", placeholder="Leave blank if unknown")
            inspection_cost_text = st.text_input("Inspection cost (PKR)", key="ww_inspection_cost", placeholder="Leave blank if unknown")
        with estimate_col2:
            testing_cost_text = st.text_input("Testing cost (PKR)", key="ww_testing_cost", placeholder="Leave blank if unknown")
            other_cost_text = st.text_input("Transport/recycling/other cost (PKR)", key="ww_other_cost", placeholder="Leave blank if unknown")
            estimated_days_text = st.text_input("Estimated workdays", key="ww_estimated_days", placeholder="Leave blank if unknown")
        estimate_source_note = st.text_input("Estimate source/reference", key="ww_estimate_source", placeholder="e.g. technician worksheet, supplier quote reference")

    def parse_optional_estimate(raw, label, whole_days=False):
        if not str(raw or "").strip():
            return None
        try:
            value = float(str(raw).strip())
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be numeric.")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{label} must be finite and non-negative.")
        if whole_days and (value <= 0 or not value.is_integer()):
            raise ValueError(f"{label} must be a positive whole number.")
        return int(value) if whole_days else value

    try:
        estimate_inputs = {
            "labour_cost_pkr": parse_optional_estimate(labour_cost_text, "Labour cost"),
            "parts_cost_pkr": parse_optional_estimate(parts_cost_text, "Parts cost"),
            "inspection_cost_pkr": parse_optional_estimate(inspection_cost_text, "Inspection cost"),
            "testing_cost_pkr": parse_optional_estimate(testing_cost_text, "Testing cost"),
            "other_cost_pkr": parse_optional_estimate(other_cost_text, "Other cost"),
            "estimated_days": parse_optional_estimate(estimated_days_text, "Estimated workdays", whole_days=True),
            "source_note": estimate_source_note.strip() or None,
        }
    except ValueError as exc:
        st.error(str(exc))
        return

    if not st.button("Generate AI Assessment", type="primary", use_container_width=True):
        return
'''
    if anchor not in assessment: raise RuntimeError('Could not locate assessment button insertion point.')
    assessment=assessment.replace(anchor,ui,1)
    # Inject estimate inputs into structured agent data.
    anchor2='''            "naive_bayes_class_probabilities": probabilities,\n        }'''
    repl2='''            "naive_bayes_class_probabilities": probabilities,
            **estimate_inputs,
        }'''
    if anchor2 not in assessment: raise RuntimeError('Could not locate assessment structured-input block.')
    assessment=assessment.replace(anchor2,repl2,1)
    # Save computed estimate returned by MCP event. Incomplete stays None.
    anchor3='''        record = Assessment(\n            case_id=str(case_id),'''
    repl3='''        estimate_result = None
        for activity in events:
            if activity.get("type") == "tool_finished" and activity.get("tool") == "estimate_case_cost_and_time_tool" and not activity.get("error"):
                raw_result = activity.get("result", "")
                try:
                    parsed_result = json.loads(raw_result) if isinstance(raw_result, str) else raw_result
                    if isinstance(parsed_result, dict):
                        estimate_result = parsed_result
                except (TypeError, ValueError, json.JSONDecodeError):
                    estimate_result = None

        saved_estimated_cost = safe_number(estimate_result.get("estimated_cost_pkr")) if isinstance(estimate_result, dict) else None
        saved_estimated_days = estimate_result.get("estimated_days") if isinstance(estimate_result, dict) else None
        if isinstance(saved_estimated_days, bool) or not isinstance(saved_estimated_days, int) or saved_estimated_days <= 0:
            saved_estimated_days = None

        record = Assessment(
            case_id=str(case_id),'''
    if anchor3 not in assessment: raise RuntimeError('Could not locate assessment persistence block.')
    assessment=assessment.replace(anchor3,repl3,1)
    assessment=assessment.replace('''            estimated_cost_pkr=None,\n            estimated_days=None,''','''            estimated_cost_pkr=saved_estimated_cost,
            estimated_days=saved_estimated_days,''',1)
    # Display estimator result in evidence and explicitly explain unknowns.
    anchor4='''        with st.expander("Full Safety Screening Result"):\n'''
    repl4='''        if estimate_result is not None:
            with st.expander("Provisional Cost and Time Estimate", expanded=True):
                st.json(estimate_result)
        else:
            st.info("No complete cost/time estimate was returned. Missing values remain Undetermined.")

        with st.expander("Full Safety Screening Result"):
'''
    if anchor4 not in assessment: raise RuntimeError('Could not locate assessment evidence display insertion point.')
    assessment=assessment.replace(anchor4,repl4,1)
write('frontend/pages/assessment.py', assessment)

# 5) Unit tests.
tests='''import pytest
from backend.cost_estimator import estimate_case_cost_and_time


def test_complete_estimate_sums_explicit_costs_and_compares_constraints():
    result = estimate_case_cost_and_time(
        labour_cost_pkr=500, parts_cost_pkr=300, inspection_cost_pkr=100,
        testing_cost_pkr=50, other_cost_pkr=0, estimated_days=2,
        budget_pkr=1000, deadline_days=3, source_note="Technician worksheet",
    )
    assert result["estimated_cost_pkr"] == 950
    assert result["estimated_days"] == 2
    assert result["budget_comparison"] == "Provisional estimate within budget"
    assert result["deadline_comparison"] == "Provisional estimate within deadline"
    assert "not independently verified" in result["verification_status"].lower()


def test_missing_cost_is_not_treated_as_zero():
    result = estimate_case_cost_and_time(
        labour_cost_pkr=100, parts_cost_pkr=0, inspection_cost_pkr=0,
        testing_cost_pkr=0, estimated_days=1,
    )
    assert result["estimated_cost_pkr"] is None
    assert result["missing_cost_fields"] == ["other_cost_pkr"]
    assert result["budget_comparison"] == "Undetermined"


def test_missing_days_keeps_estimate_incomplete():
    result = estimate_case_cost_and_time(
        labour_cost_pkr=100, parts_cost_pkr=0, inspection_cost_pkr=0,
        testing_cost_pkr=0, other_cost_pkr=0,
    )
    assert result["estimated_cost_pkr"] == 100
    assert result["estimated_days"] is None
    assert result["status"] == "incomplete"


@pytest.mark.parametrize("value", [-1, float("inf"), "abc"])
def test_invalid_cost_rejected(value):
    with pytest.raises(ValueError):
        estimate_case_cost_and_time(labour_cost_pkr=value)


def test_invalid_days_rejected():
    with pytest.raises(ValueError):
        estimate_case_cost_and_time(estimated_days=1.5)
'''
write('tests/test_cost_estimator.py', tests)

print('Phase 11 files installed with backups where applicable.')
print('Modified: backend/cost_estimator.py, mcp_server/server.py, agent/agent.py, frontend/pages/assessment.py, tests/test_cost_estimator.py')
print('Run: python -m compileall backend/cost_estimator.py mcp_server/server.py agent/agent.py frontend/pages/assessment.py')
print('Then: python -m pytest -q tests/test_cost_estimator.py')
