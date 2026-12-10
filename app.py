
import streamlit as st

from frontend.pages.case_entry import show_case_entry
from frontend.pages.assessment import show_ai_assessment

st.set_page_config(
    page_title="WasteWise AI",
    page_icon="♻️",
    layout="wide"
)

st.sidebar.title("WasteWise AI")

page = st.sidebar.radio(
    "Navigation",
    ["New Case", "AI Assessment"]
)

if page == "New Case":
    show_case_entry()

elif page == "AI Assessment":
    show_ai_assessment()
