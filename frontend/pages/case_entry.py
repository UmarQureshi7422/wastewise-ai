
import streamlit as st
from backend.schemas import Case
from backend.services import create_case, get_all_cases


def show_case_entry():

    st.title("WasteWise AI")
    st.subheader("Register Discarded Equipment")

    with st.form("case_entry_form"):

        case_id = st.text_input("Case ID")

        equipment_type = st.selectbox(
            "Equipment Type",
            [
                "Electric Fan",
                "Small Motor",
                "Circuit Board",
                "Power Supply Module",
                "Other"
            ]
        )

        description = st.text_area(
            "Equipment Description"
        )

        budget = st.number_input(
            "Available Budget (PKR)",
            min_value=0,
            value=1000
        )

        turnaround = st.number_input(
            "Turnaround Time (Days)",
            min_value=1,
            value=3
        )

        desired_function = st.text_input(
            "Desired Function"
        )

        constraints = st.text_area(
            "Technical Constraints"
        )

        submitted = st.form_submit_button("Register Case")

        if submitted:

            if not case_id.strip() or not description.strip():
                st.warning("Please enter a Case ID and description.")

            else:
                new_case = Case(
                    case_id=case_id.strip(),
                    equipment_type=equipment_type,
                    description=description,
                    budget_pkr=budget,
                    turnaround_days=turnaround,
                    desired_function=desired_function,
                    technical_constraints=constraints
                )

                try:
                    create_case(new_case)
                    st.success("Case registered successfully!")

                except Exception as error:
                    st.error(f"Could not register case: {error}")

    st.divider()

    st.subheader("Registered Cases")

    cases = get_all_cases()

    if cases:
        st.dataframe(cases, use_container_width=True)
    else:
        st.info("No cases registered yet.")
