
import streamlit as st
import textwrap

from frontend.pages.case_entry import show_case_entry
from frontend.pages.assessment import show_ai_assessment


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="WasteWise AI | Recovery Intelligence",
    page_icon="♻️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# SESSION STATE
# =========================================================

if "ww_entered" not in st.session_state:
    st.session_state.ww_entered = False

if "ww_theme" not in st.session_state:
    st.session_state.ww_theme = "Dark"

if "ww_page" not in st.session_state:
    st.session_state.ww_page = "Overview"


# =========================================================
# THEME COLORS
# =========================================================

if st.session_state.ww_theme == "Dark":

    BG = "#0B1511"
    SIDEBAR = "#10231A"
    PANEL = "#14271D"
    PANEL_ALT = "#1B3326"
    TEXT = "#F1F7F2"
    MUTED = "#A6B9AA"
    ACCENT = "#55D6A0"
    ACCENT_DARK = "#173F2D"
    BORDER = "#294536"
    HERO_GLOW = "rgba(55, 190, 125, 0.13)"

else:

    BG = "#F3F8F4"
    SIDEBAR = "#E8F1EA"
    PANEL = "#FFFFFF"
    PANEL_ALT = "#EAF3ED"
    TEXT = "#17271D"
    MUTED = "#637568"
    ACCENT = "#168653"
    ACCENT_DARK = "#D9EFE1"
    BORDER = "#D6E5DA"
    HERO_GLOW = "rgba(30, 150, 85, 0.10)"


# =========================================================
# HTML RENDERER
# =========================================================

def render_html(content):

    html_content = textwrap.dedent(content).strip()

    st.html(html_content)


# =========================================================
# GLOBAL DESIGN SYSTEM
# =========================================================

render_html(f"""
<style>

@import url(
'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap'
);

:root {{
    --bg: {BG};
    --sidebar: {SIDEBAR};
    --panel: {PANEL};
    --panel-alt: {PANEL_ALT};
    --text: {TEXT};
    --muted: {MUTED};
    --accent: {ACCENT};
    --accent-dark: {ACCENT_DARK};
    --border: {BORDER};
    --hero-glow: {HERO_GLOW};
}}

/* Main application */

html, body, [data-testid="stAppViewContainer"] {{
    background: var(--bg);
    color: var(--text);
    font-family: 'Inter', sans-serif;
}}

[data-testid="stHeader"] {{
    background: transparent;
}}

[data-testid="stToolbar"] {{
    visibility: hidden;
    height: 0;
}}

#MainMenu, footer {{
    visibility: hidden;
}}

.block-container {{
    max-width: 1450px;
    padding-top: 2.2rem;
    padding-bottom: 3rem;
}}

h1, h2, h3, h4, p, label {{
    color: var(--text);
    font-family: 'Inter', sans-serif;
}}

[data-testid="stMarkdownContainer"] {{
    color: var(--text);
}}

/* Sidebar */

[data-testid="stSidebar"] {{
    background: var(--sidebar);
    border-right: 1px solid var(--border);
}}

[data-testid="stSidebar"] > div:first-child {{
    background: var(--sidebar);
}}

/* Inputs */

[data-baseweb="select"] > div {{
    background: var(--panel);
    border-color: var(--border);
    color: var(--text);
    border-radius: 10px;
}}

[data-baseweb="select"] * {{
    color: var(--text);
}}

[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea {{
    background: var(--panel);
    color: var(--text);
    border-color: var(--border);
    border-radius: 9px;
}}

/* Radio buttons */

div[data-testid="stRadio"] label {{
    color: var(--text);
}}

/* Buttons */

div.stButton > button {{
    min-height: 48px;
    border-radius: 11px;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #092015;
    font-weight: 800;
    font-family: 'Inter', sans-serif;
    transition: all 0.2s ease;
}}

div.stButton > button:hover {{
    background: var(--accent);
    color: #092015;
    border-color: var(--accent);
    transform: translateY(-2px);
    box-shadow: 0 8px 22px var(--hero-glow);
}}

div.stButton > button:focus {{
    box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--accent);
}}

/* Alerts and status messages */

[data-testid="stAlert"],
[data-baseweb="notification"] {{
    background: var(--panel) !important;
    border: 1px solid var(--border) !important;
    border-radius: 12px !important;
    color: var(--text) !important;
}}

[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-baseweb="notification"] p,
[data-baseweb="notification"] span {{
    color: var(--text) !important;
}}

[data-testid="stStatusWidget"] {{
    background: var(--panel) !important;
    color: var(--text) !important;
    border: 1px solid var(--border) !important;
}}

[data-testid="stSpinner"] p {{
    color: var(--accent) !important;
}}

[data-testid="stProgress"] > div {{
    background: var(--panel-alt) !important;
}}

[data-testid="stProgress"] [role="progressbar"] {{
    background: var(--accent) !important;
}}

/* Branding */

.ww-brand {{
    font-size: 13px;
    font-weight: 900;
    letter-spacing: 3px;
    color: var(--accent);
    text-transform: uppercase;
}}

.ww-muted {{
    color: var(--muted);
}}

/* Welcome hero */

.ww-hero {{
    position: relative;
    overflow: hidden;
    text-align: center;
    padding: 65px 35px 42px;
    border: 1px solid var(--border);
    border-radius: 26px;
    background:
        radial-gradient(
            circle at 50% 20%,
            var(--hero-glow),
            transparent 55%
        ),
        var(--panel);
}}

.ww-logo {{
    font-size: 58px;
    line-height: 1.2;
    margin-bottom: 14px;
}}

.ww-title {{
    font-size: clamp(40px, 6vw, 68px);
    font-weight: 900;
    line-height: 1.05;
    letter-spacing: -3px;
    color: var(--text);
    margin: 0;
}}

.ww-subtitle {{
    color: var(--accent);
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 2px;
    text-transform: uppercase;
    margin-top: 18px;
}}

.ww-description {{
    max-width: 700px;
    margin: 20px auto 0;
    color: var(--muted);
    line-height: 1.9;
    font-size: 15px;
}}

.ww-eyebrow {{
    color: var(--accent);
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2.5px;
    text-transform: uppercase;
}}

/* Dashboard cards */

.ww-section-title {{
    color: var(--text);
    font-size: 23px;
    font-weight: 800;
    letter-spacing: -0.5px;
}}

.ww-card {{
    height: 100%;
    min-height: 175px;
    padding: 24px;
    border: 1px solid var(--border);
    border-radius: 17px;
    background: var(--panel);
    transition: transform 0.22s ease, border-color 0.22s ease;
}}

.ww-card:hover {{
    transform: translateY(-4px);
    border-color: var(--accent);
}}

.ww-card-icon {{
    font-size: 29px;
    margin-bottom: 16px;
}}

.ww-card-title {{
    color: var(--text);
    font-size: 17px;
    font-weight: 800;
    margin-bottom: 9px;
}}

.ww-card-description {{
    color: var(--muted);
    font-size: 13px;
    line-height: 1.75;
}}

.ww-divider {{
    border: 0;
    border-top: 1px solid var(--border);
    margin: 30px 0;
}}

/* Sidebar branding */

.ww-sidebar-brand {{
    padding: 10px 0 22px;
}}

.ww-sidebar-logo {{
    color: var(--accent);
    font-size: 19px;
    font-weight: 900;
    letter-spacing: 3px;
}}

.ww-sidebar-subtitle {{
    color: var(--muted);
    font-size: 11px;
    margin-top: 6px;
}}

.ww-sidebar-footer {{
    color: var(--muted);
    font-size: 11px;
    line-height: 1.8;
    margin-top: 35px;
    border-top: 1px solid var(--border);
    padding-top: 20px;
}}

/* Animated entrance door */

.ww-door-scene {{
    height: 210px;
    display: flex;
    justify-content: center;
    align-items: center;
    perspective: 1000px;
    margin: 22px auto 12px;
}}

.ww-door-frame {{
    position: relative;
    width: 200px;
    height: 175px;
    border: 6px solid var(--accent);
    border-bottom: 0;
    border-radius: 12px 12px 0 0;
    background: var(--accent-dark);
    box-shadow: 0 0 45px var(--hero-glow);
    overflow: hidden;
}}

.ww-door {{
    position: absolute;
    top: 0;
    width: 50%;
    height: 100%;
    border: 2px solid var(--accent);
    background: linear-gradient(145deg, #245D40, #103622);
}}

.ww-door-left {{
    left: 0;
    transform-origin: left center;
    animation: openLeft 3s ease-in-out infinite alternate;
}}

.ww-door-right {{
    right: 0;
    transform-origin: right center;
    animation: openRight 3s ease-in-out infinite alternate;
}}

.ww-door-handle {{
    position: absolute;
    top: 50%;
    right: 10px;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #D7F7E3;
}}

.ww-door-right .ww-door-handle {{
    right: auto;
    left: 10px;
}}

@keyframes openLeft {{
    from {{ transform: rotateY(0deg); }}
    to {{ transform: rotateY(-48deg); }}
}}

@keyframes openRight {{
    from {{ transform: rotateY(0deg); }}
    to {{ transform: rotateY(48deg); }}
}}

.ww-footer {{
    text-align: center;
    color: var(--muted);
    font-size: 11px;
    line-height: 1.8;
    padding-top: 30px;
}}

@media (prefers-reduced-motion: reduce) {{
    .ww-door-left,
    .ww-door-right {{
        animation: none;
    }}
}}

</style>
""")


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    render_html("""
    <div class="ww-sidebar-brand">
        <div class="ww-sidebar-logo">♻ WASTEWISE AI</div>
        <div class="ww-sidebar-subtitle">
            E-Waste Recovery Intelligence
        </div>
    </div>
    """)

    st.divider()

    st.markdown("**APPEARANCE**")

    theme_choice = st.selectbox(
        "Theme",
        ["Dark", "Light"],
        index=0 if st.session_state.ww_theme == "Dark" else 1,
        label_visibility="collapsed"
    )

    if theme_choice != st.session_state.ww_theme:
        st.session_state.ww_theme = theme_choice
        st.rerun()

    st.divider()

    if st.session_state.ww_entered:

        st.markdown("**WORKSPACE**")

        pages = [
            "Overview",
            "New Case",
            "AI Assessment"
        ]

        st.session_state.ww_page = st.radio(
            "Navigation",
            pages,
            index=pages.index(st.session_state.ww_page),
            label_visibility="collapsed"
        )

        st.divider()

        if st.button(
            "← Welcome Screen",
            width="stretch"
        ):
            st.session_state.ww_entered = False
            st.session_state.ww_page = "Overview"
            st.rerun()

    render_html("""
    <div class="ww-sidebar-footer">
        <b>RESEARCH & DEVELOPMENT</b><br>
        Intelligent Electronic Waste Recovery<br><br>
        WasteWise AI · Project Interface
    </div>
    """)


# =========================================================
# START / WELCOME SCREEN
# =========================================================

if not st.session_state.ww_entered:

    render_html("""
    <div class="ww-brand">
        RESEARCH · INTELLIGENCE · SUSTAINABILITY
    </div>
    """)

    st.write("")

    render_html("""
    <div class="ww-hero">

        <div class="ww-logo">♻️</div>

        <h1 class="ww-title">WasteWise AI</h1>

        <div class="ww-subtitle">
            Intelligent E-Waste Recovery & Decision Support
        </div>

        <p class="ww-description">
            Transform discarded electronics into informed recovery
            opportunities. Combine computer vision, machine learning,
            knowledge retrieval and AI-assisted reasoning in one
            intelligent recovery workspace.
        </p>

        <div class="ww-door-scene">
            <div class="ww-door-frame">
                <div class="ww-door ww-door-left">
                    <div class="ww-door-handle"></div>
                </div>
                <div class="ww-door ww-door-right">
                    <div class="ww-door-handle"></div>
                </div>
            </div>
        </div>

        <div class="ww-eyebrow">
            YOUR RECOVERY WORKSPACE AWAITS
        </div>

    </div>
    """)

    st.write("")

    _, center, _ = st.columns([1, 1.5, 1])

    with center:

        if st.button(
            "ENTER WASTEWISE AI  →",
            width="stretch"
        ):
            st.session_state.ww_entered = True
            st.session_state.ww_page = "Overview"
            st.rerun()

    render_html("""
    <div class="ww-footer">
        A research-oriented electronic waste decision-support platform.<br>
        AI predictions require appropriate technical verification.
    </div>
    """)


# =========================================================
# MAIN WORKSPACE
# =========================================================

else:

    page = st.session_state.ww_page

    # -----------------------------------------------------
    # OVERVIEW
    # -----------------------------------------------------

    if page == "Overview":

        render_html("""
        <div class="ww-brand">
            WASTEWISE AI / WORKSPACE
        </div>
        """)

        st.title("Recovery Intelligence Dashboard")

        st.markdown(
            """
            Explore your electronic waste cases, evaluate recovery
            opportunities and generate evidence-based recommendations.
            """
        )

        render_html("""
        <hr class="ww-divider">
        <div class="ww-eyebrow">APPLICATION MODULES</div>
        <div class="ww-section-title">Your workspace</div>
        """)

        st.write("")

        col1, col2 = st.columns(2, gap="large")

        with col1:

            render_html("""
            <div class="ww-card">
                <div class="ww-card-icon">📁</div>
                <div class="ww-card-title">
                    Case Registration
                </div>
                <div class="ww-card-description">
                    Create and register e-waste cases with images,
                    descriptions, budgets, deadlines and technical
                    requirements.
                </div>
            </div>
            """)

            st.write("")

            if st.button(
                "REGISTER A NEW CASE  →",
                width="stretch"
            ):
                st.session_state.ww_page = "New Case"
                st.rerun()

        with col2:

            render_html("""
            <div class="ww-card">
                <div class="ww-card-icon">🧠</div>
                <div class="ww-card-title">
                    AI Assessment
                </div>
                <div class="ww-card-description">
                    Analyze visual predictions, retrieve reference
                    knowledge and compare four potential recovery
                    pathways.
                </div>
            </div>
            """)

            st.write("")

            if st.button(
                "OPEN AI ASSESSMENT  →",
                width="stretch"
            ):
                st.session_state.ww_page = "AI Assessment"
                st.rerun()

        render_html("""
        <hr class="ww-divider">
        <div class="ww-eyebrow">RECOVERY FRAMEWORK</div>
        <div class="ww-section-title">Four decision pathways</div>
        """)

        st.write("")

        pathway_data = [
            (
                "🔧",
                "Repair",
                "Evaluate whether the existing device can be repaired."
            ),
            (
                "♻️",
                "Recover",
                "Assess components for potential reuse."
            ),
            (
                "💡",
                "Repurpose",
                "Explore alternative applications for components."
            ),
            (
                "🔍",
                "Inspect",
                "Refer uncertain cases for specialist inspection."
            )
        ]

        columns = st.columns(4, gap="medium")

        for column, (icon, title, description) in zip(
            columns,
            pathway_data
        ):

            with column:

                render_html(f"""
                <div class="ww-card">
                    <div class="ww-card-icon">{icon}</div>
                    <div class="ww-card-title">{title}</div>
                    <div class="ww-card-description">
                        {description}
                    </div>
                </div>
                """)

        render_html("""
        <div class="ww-footer">
            WasteWise AI · Intelligent E-Waste Recovery<br>
            Decision support only. Technician verification is required
            for engineering and safety decisions.
        </div>
        """)

    # -----------------------------------------------------
    # NEW CASE
    # -----------------------------------------------------

    elif page == "New Case":

        render_html("""
        <div class="ww-brand">
            WASTEWISE AI / CASE REGISTRATION
        </div>
        """)

        show_case_entry()

    # -----------------------------------------------------
    # AI ASSESSMENT
    # -----------------------------------------------------

    elif page == "AI Assessment":

        render_html("""
        <div class="ww-brand">
            WASTEWISE AI / INTELLIGENT ASSESSMENT
        </div>
        """)

        show_ai_assessment()
