from pathlib import Path
import re
import uuid
import streamlit as st

from backend.database import BASE_DIR, initialize_database
from backend.schemas import Case
from backend.services import create_case, get_all_cases

UPLOAD_DIR = BASE_DIR / "data" / "case_images"
ALLOWED_TYPES = ["jpg", "jpeg", "png", "webp"]

def _save_image(uploaded, case_id):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    suffix = Path(uploaded.name).suffix.lower()
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", case_id)
    target = UPLOAD_DIR / f"{safe_id}_{uuid.uuid4().hex[:8]}{suffix}"
    target.write_bytes(uploaded.getvalue())
    return str(target.resolve())

def show_case_entry():
    initialize_database()
    st.title("WasteWise AI")
    st.subheader("Register Discarded Equipment")
    with st.form("case_entry_form", clear_on_submit=False):
        case_id = st.text_input("Case ID")
        equipment_type = st.selectbox("Equipment Type", [
            "Electric Fan", "Small Motor", "Circuit Board",
            "Power Supply Module", "Other"
        ])
        description = st.text_area("Equipment Description")
        budget = st.number_input("Available Budget (PKR)", min_value=0.0, value=1000.0)
        turnaround = st.number_input("Turnaround Time (Days)", min_value=1, value=3)
        desired_function = st.text_input("Desired Function")
        constraints = st.text_area("Technical Constraints")
        image = st.file_uploader(
            "Equipment / component image (saved with this case)",
            type=ALLOWED_TYPES,
            help="Upload once during registration. Assessment will reuse this saved image."
        )
        submitted = st.form_submit_button("Register Case")
    if submitted:
        case_id_clean = case_id.strip()
        if not case_id_clean or not description.strip():
            st.warning("Please enter a Case ID and equipment description.")
        elif image is None:
            st.warning("Please upload an equipment image before registering this case.")
        else:
            saved_path = None
            try:
                saved_path = _save_image(image, case_id_clean)
                record = Case(
                    case_id=case_id_clean,
                    equipment_type=equipment_type,
                    description=description.strip(),
                    budget_pkr=budget,
                    turnaround_days=int(turnaround),
                    desired_function=desired_function.strip() or None,
                    technical_constraints=constraints.strip() or None,
                    image_path=saved_path,
                )
                create_case(record)
                st.success("Case and image registered successfully. Assessment can reuse both.")
            except Exception as exc:
                if saved_path:
                    try:
                        Path(saved_path).unlink(missing_ok=True)
                    except OSError:
                        pass
                st.error(f"Could not register case: {exc}")

    st.divider()
    st.subheader("Registered Cases")
    try:
        cases = get_all_cases()
        if cases:
            display = [{
                "Case ID": row["case_id"],
                "Equipment": row["equipment_type"],
                "Budget (PKR)": row["budget_pkr"],
                "Turnaround (days)": row["turnaround_days"],
                "Image saved": bool(row.get("image_path")),
                "Created": row.get("created_at"),
            } for row in cases]
            st.dataframe(display, use_container_width=True)
        else:
            st.info("No cases registered yet.")
    except Exception as exc:
        st.error(f"Could not load registered cases: {exc}")
