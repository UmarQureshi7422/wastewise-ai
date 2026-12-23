"""Transparent, input-driven cost and turnaround estimation for WasteWise AI."""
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
