
import streamlit as st

from agent.llm_engine import generate_ai_response
from backend.constraint_evaluator import evaluate_constraints
from backend.safety_screening import screen_safety
from backend.schemas import Assessment
from backend.services import get_all_cases, save_assessment
from models.classifier import predict_case


def show_ai_assessment():

    st.title("WasteWise AI Assessment")

    st.write(
        "Assess registered equipment for potential repair, "
        "parts recovery and repurposing."
    )

    # STEP 1: Load registered cases.
    try:
        cases = get_all_cases()

    except Exception as error:
        st.error(f"Could not load registered cases: {error}")
        return

    if not cases:
        st.info(
            "No registered cases are available. "
            "Please register a case under New Case first."
        )
        return

    case_ids = [case["case_id"] for case in cases]

    selected_case_id = st.selectbox(
        "Select a registered case",
        case_ids
    )

    selected_case = next(
        case for case in cases
        if case["case_id"] == selected_case_id
    )

    # STEP 2: Display the selected case.
    st.subheader("Selected Case")

    st.write("**Case ID:**", selected_case["case_id"])
    st.write("**Equipment:**", selected_case["equipment_type"])
    st.write("**Description:**", selected_case["description"])

    budget = selected_case["budget_pkr"]
    turnaround = selected_case["turnaround_days"]

    st.write(
        "**Available budget:**",
        f"PKR {budget:,.2f}" if budget is not None
        else "Not provided"
    )

    st.write(
        "**Turnaround time:**",
        f"{turnaround} days" if turnaround is not None
        else "Not provided"
    )

    st.write(
        "**Desired function:**",
        selected_case["desired_function"] or "Not provided"
    )

    st.write(
        "**Technical constraints:**",
        selected_case["technical_constraints"] or "Not provided"
    )

    st.divider()

    # STEP 3: Generate assessment.
    if st.button("Generate AI Assessment", type="primary"):

        response_placeholder = st.empty()

        try:
            with st.spinner("Preparing assessment..."):

                equipment_type = selected_case["equipment_type"]
                description = selected_case["description"]

                # Safety screening.
                safety_result = screen_safety(description)

                # Supporting Naive Bayes prediction.
                ml_result = predict_case(
                    equipment_type=equipment_type,
                    symptom=description,
                    visible_condition="",
                    inspection_category=""
                )

                # Deterministic Python constraint evaluation.
                constraint_result = evaluate_constraints(
                    budget_pkr=budget,
                    deadline_days=turnaround,
                    verified_cost_pkr=None,
                    verified_days=None,
                    safety_flag=safety_result["safety_flag"]
                )

                # Prepare exact case information.
                desired_function = (
                    selected_case["desired_function"] or "Not provided"
                )

                technical_constraints = (
                    selected_case["technical_constraints"] or "Not provided"
                )

                prompt = f"""
ASSESSMENT REQUEST

CASE INFORMATION

Case ID: {selected_case["case_id"]}
Equipment: {equipment_type}
Reported condition: {description}
Available budget: {budget}
Available turnaround: {turnaround} days
Desired function: {desired_function}
Technical constraints: {technical_constraints}

NAIVE BAYES CLASSIFIER RESULTS

Predicted classification:
{ml_result["predicted_class"]}

Class probabilities:
{ml_result["class_probabilities"]}

Uncertain prediction:
{ml_result["uncertain"]}

Review required:
{ml_result["review_required"]}

The classifier is a supporting baseline trained on a small
illustrative dataset. It is not a verified engineering diagnosis.

PYTHON SAFETY SCREENING RESULTS

Detected indicators:
{safety_result["detected_indicators"]}

Safety flag:
{safety_result["safety_flag"]}

Safety status:
{safety_result["safety_status"]}

PYTHON CONSTRAINT EVALUATION RESULTS

Budget status:
{constraint_result["budget_status"]}

Deadline status:
{constraint_result["deadline_status"]}

Safety status:
{constraint_result["safety_status"]}

Overall feasibility:
{constraint_result["overall_feasibility"]}

TECHNICAL EVIDENCE RESTRICTIONS

1. Do not infer a specific electrical fault from symptoms alone.
2. Do not assume motor type, commutation method, wiring
   arrangement, or component failure.
3. Do not present possible causes as confirmed diagnoses.
4. Do not claim that a symptom proves an electrical hazard.
5. Distinguish reported symptoms from detected safety indicators.
6. Do not identify components as functional or reusable without
   inspection evidence.
7. Do not invent component prices, repair costs, or time estimates.
8. Do not contradict the Python safety or constraint results.
9. If the classifier is uncertain, explicitly mention it.
10. If evidence is insufficient, state that the assessment
    is provisional.
11. A qualified technician must inspect the equipment before
    repair, reuse, or component recovery.
12. Do not independently certify safety or make a final
    engineering decision.

RECOVERY PATHWAY GUIDANCE

- A detected safety indicator requires specialist inspection.
- If no listed indicator is detected, technician inspection
  is still required.
- If evidence is insufficient, explain why a final recovery
  pathway cannot yet be confirmed.
- Treat the classifier output as supporting evidence only.
- Do not claim that repair, parts recovery, or recycling
  is confirmed without adequate evidence.

OUTPUT FORMAT

1. CASE SUMMARY
2. ML CLASSIFICATION EVIDENCE
3. PRELIMINARY RECOVERY PATHWAY
4. POTENTIALLY REUSABLE COMPONENTS
5. BUDGET AND TIME EVALUATION
6. MISSING INFORMATION
7. SAFETY WARNINGS
8. TECHNICIAN APPROVAL REQUIREMENTS
9. PROVISIONAL FINAL RECOMMENDATION

Use concise, professional language.
"""

            # STEP 4: Stream the LLM response into Streamlit.
            st.subheader("AI Assessment — Live Generation")

            with st.spinner("Qwen is generating the assessment..."):

                ai_result = generate_ai_response(
                    prompt,
                    on_token=lambda current_text:
                        response_placeholder.markdown(current_text)
                )

            # Ensure the final complete response is displayed.
            response_placeholder.markdown(ai_result)

            # STEP 5: Prepare database record.
            warnings = (
                ", ".join(safety_result["detected_indicators"])
                if safety_result["detected_indicators"]
                else "No listed warning indicators detected. "
                     "Technician inspection is still required."
            )

            missing_information = (
                "Verified repair cost, verified turnaround estimate, "
                "and physical component inspection results are unavailable."
            )

            assessment = Assessment(
                case_id=selected_case["case_id"],
                predicted_class=ml_result["predicted_class"],
                recommended_pathway=None,
                estimated_cost_pkr=None,
                estimated_days=None,
                safety_warnings=warnings,
                missing_information=missing_information,
                ai_reasoning=ai_result
            )

            # STEP 6: Save completed assessment.
            try:
                assessment_id = save_assessment(assessment)

            except Exception as error:
                st.error(
                    "The AI assessment was generated, but saving it "
                    f"to the database failed: {error}"
                )
                return

            # STEP 7: Display supporting results.
            st.success(
                f"Assessment saved successfully. "
                f"Record ID: {assessment_id}"
            )

            st.subheader("Safety Screening")

            st.write(
                "**Detected indicators:**",
                ", ".join(safety_result["detected_indicators"])
                if safety_result["detected_indicators"]
                else "None of the listed indicators detected."
            )

            st.write(
                "**Safety status:**",
                safety_result["safety_status"]
            )

            st.subheader("Naive Bayes Classification")

            st.write(
                "**Predicted classification:**",
                ml_result["predicted_class"]
            )

            st.write(
                "**Prediction uncertain:**",
                "Yes" if ml_result["uncertain"] else "No"
            )

            st.write("**Class probabilities:**")
            st.json(ml_result["class_probabilities"])

            st.caption(
                "Supporting ML prediction only. The classifier uses "
                "a small illustrative dataset and is not validated "
                "for real-world engineering decisions."
            )

            st.subheader("Python Constraint Evaluation")

            st.write(
                "**Budget status:**",
                constraint_result["budget_status"]
            )

            st.write(
                "**Deadline status:**",
                constraint_result["deadline_status"]
            )

            st.write(
                "**Safety status:**",
                constraint_result["safety_status"]
            )

            st.write(
                "**Overall feasibility:**",
                constraint_result["overall_feasibility"]
            )

            st.info(
                "Preliminary AI decision support only. ML predictions "
                "and keyword screening do not establish equipment "
                "safety or functionality. Qualified technician "
                "inspection and approval are required before repair "
                "or reuse."
            )

        except Exception as error:
            st.error(f"AI assessment failed: {error}")
