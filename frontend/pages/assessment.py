
import streamlit as st

from agent.llm_engine import generate_ai_response
from backend.constraint_evaluator import evaluate_constraints
from backend.safety_screening import screen_safety
from models.classifier import predict_case


def show_ai_assessment():

    st.title("WasteWise AI Assessment")

    st.write(
        "Evaluate discarded equipment and identify "
        "potential repair, recovery and repurposing options."
    )

    st.subheader("Equipment Information")

    equipment_type = st.selectbox(
        "Equipment type",
        [
            "Electric Fan",
            "Small Motor",
            "Circuit Board",
            "Power Supply Module",
            "Other"
        ]
    )

    description = st.text_area(
        "Describe the equipment condition",
        placeholder="Example: Fan has weak airflow..."
    )

    budget = st.number_input(
        "Available budget (PKR)",
        min_value=0,
        value=1000
    )

    turnaround = st.number_input(
        "Available turnaround time (days)",
        min_value=1,
        value=3
    )

    if st.button("Generate AI Assessment"):

        if not description.strip():

            st.warning(
                "Please describe the equipment condition."
            )

        else:

            with st.spinner("WasteWise AI is assessing..."):

                try:

                    # STEP 1: Screen reported safety indicators.
                    safety_result = screen_safety(description)

                    # STEP 2: Generate supporting ML prediction.
                    ml_result = predict_case(
                        equipment_type=equipment_type,
                        symptom=description,
                        visible_condition="",
                        inspection_category=""
                    )

                    # STEP 3: Evaluate constraints using Python.
                    constraint_result = evaluate_constraints(
                        budget_pkr=budget,
                        deadline_days=turnaround,
                        verified_cost_pkr=None,
                        verified_days=None,
                        safety_flag=safety_result["safety_flag"]
                    )

                    # STEP 4: Prepare the AI prompt.
                    prompt = f"""
You are WasteWise AI, an electronic waste recovery
and circular economy decision-support assistant.

CASE INFORMATION

Equipment: {equipment_type}
Condition: {description}
Available budget: PKR {budget}
Available turnaround: {turnaround} days

NAIVE BAYES CLASSIFIER RESULTS

Predicted classification:
{ml_result["predicted_class"]}

Class probabilities:
{ml_result["class_probabilities"]}

Uncertain prediction:
{ml_result["uncertain"]}

Review required:
{ml_result["review_required"]}

IMPORTANT:
The classifier is a supporting baseline model trained
on a small illustrative dataset. Its prediction is not
a verified engineering conclusion and must not be
treated as the final recovery decision.

PYTHON SAFETY SCREENING RESULTS

Detected indicators:
{safety_result["detected_indicators"]}

Safety flag:
{safety_result["safety_flag"]}

Safety status:
{safety_result["safety_status"]}

PYTHON CONSTRAINT EVALUATION

Budget status:
{constraint_result["budget_status"]}

Deadline status:
{constraint_result["deadline_status"]}

Safety status:
{constraint_result["safety_status"]}

Overall feasibility:
{constraint_result["overall_feasibility"]}

ASSESSMENT RULES

1. Use only supplied case information and explicitly
   identified evidence.

2. Treat Naive Bayes as supporting evidence, not as
   the final decision-maker.

3. Never invent repair costs, component prices,
   technical specifications or turnaround estimates.

4. Never claim budget or deadline feasibility when
   Python reports Undetermined.

5. Treat detected safety indicators as mandatory
   specialist inspection warnings.

6. Even if no warning indicators are detected,
   qualified technician inspection remains required.

7. Identify potentially reusable components only
   as candidates requiring inspection.

8. Do not certify electrical safety.

9. Clearly distinguish confirmed information,
   assumptions and missing information.

10. Do not contradict Python constraint results.

11. If ML prediction is uncertain, explicitly mention
    that uncertainty.

12. If evidence is insufficient, state that the
    recommendation is provisional.

OUTPUT FORMAT

1. CASE SUMMARY
2. ML CLASSIFICATION EVIDENCE
3. RECOMMENDED RECOVERY PATHWAY
4. POTENTIALLY REUSABLE COMPONENTS
5. BUDGET AND TIME EVALUATION
6. MISSING INFORMATION
7. SAFETY WARNINGS
8. TECHNICIAN APPROVAL REQUIREMENTS
9. FINAL RECOMMENDATION
"""

                    # STEP 5: Generate the LLM assessment.
                    ai_result = generate_ai_response(prompt)

                    # STEP 6: Display safety results.
                    st.subheader("Safety Screening")

                    indicators = safety_result["detected_indicators"]

                    st.write(
                        "**Detected indicators:**",
                        ", ".join(indicators) if indicators
                        else "None of the listed indicators detected."
                    )

                    st.write(
                        "**Safety status:**",
                        safety_result["safety_status"]
                    )

                    # STEP 7: Display ML results.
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
                        "Supporting ML prediction only. "
                        "The model uses a small illustrative dataset "
                        "and has not been validated for real-world use."
                    )

                    # STEP 8: Display Python constraint results.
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

                    # STEP 9: Display LLM assessment.
                    st.divider()

                    st.subheader("AI Assessment Result")

                    st.write(ai_result)

                    st.info(
                        "Preliminary AI decision support only. "
                        "ML predictions and keyword screening do not "
                        "establish equipment safety or functionality. "
                        "Qualified technician inspection and approval "
                        "are required before repair or reuse."
                    )

                except Exception as error:

                    st.error(
                        f"AI assessment failed: {error}"
                    )
