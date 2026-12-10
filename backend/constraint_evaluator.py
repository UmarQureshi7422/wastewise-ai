
def evaluate_constraints(
    budget_pkr,
    deadline_days,
    verified_cost_pkr=None,
    verified_days=None,
    safety_flag=False
):
    """
    Evaluate budget, deadline and safety using supplied evidence.

    Cost and time are only evaluated when verified values exist.
    """

        # Input validation
    if budget_pkr < 0:
        raise ValueError("Budget cannot be negative.")

    if deadline_days <= 0:
        raise ValueError("Deadline must be greater than zero.")

    if verified_cost_pkr is not None and verified_cost_pkr < 0:
        raise ValueError("Verified cost cannot be negative.")

    if verified_days is not None and verified_days <= 0:
        raise ValueError("Verified turnaround time must be greater than zero.")
    
    # Budget evaluation
    if verified_cost_pkr is None:
        budget_status = "Undetermined"
        remaining_budget_pkr = None
    else:
        budget_status = (
            "Within budget"
            if verified_cost_pkr <= budget_pkr
            else "Over budget"
        )
        remaining_budget_pkr = budget_pkr - verified_cost_pkr

    # Deadline evaluation
    if verified_days is None:
        deadline_status = "Undetermined"
    else:
        deadline_status = (
            "Within deadline"
            if verified_days <= deadline_days
            else "Beyond deadline"
        )

    # Safety evaluation
    safety_status = (
        "Specialist inspection required"
        if safety_flag
        else "Technician inspection still required"
    )

    # Overall feasibility
    if safety_flag:
        overall_feasibility = "Safety review required"
    elif (
        budget_status == "Undetermined"
        or deadline_status == "Undetermined"
    ):
        overall_feasibility = "Undetermined"
    elif (
        budget_status == "Within budget"
        and deadline_status == "Within deadline"
    ):
        overall_feasibility = "Meets supplied constraints"
    else:
        overall_feasibility = "Does not meet supplied constraints"

    return {
        "budget_status": budget_status,
        "remaining_budget_pkr": remaining_budget_pkr,
        "deadline_status": deadline_status,
        "safety_status": safety_status,
        "overall_feasibility": overall_feasibility
    }
