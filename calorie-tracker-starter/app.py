"""AI Calorie Tracker: app entry point.

First open: Welcome (name + daily targets, no login). After that: Today, Add food and
History & Goals, with a tab bar at the bottom like a phone app.

Run locally:  python -m streamlit run app.py   (or click Run on run_app.py in VS Code)
"""
import streamlit as st

from services import db, theme
from services.ui import clean_name

st.set_page_config(page_title="Calorie Tracker", page_icon="🥗", layout="centered",
                   initial_sidebar_state="collapsed")
theme.inject()


@st.cache_resource(show_spinner="Getting things ready…")
def upgrade_database_once() -> bool:
    """Runs once per server start: adds anything newer code needs to the database."""
    try:
        db.upgrade_schema()
        return True
    except Exception as exc:  # the screens show their own friendly error if the database is down
        print(f"Database upgrade skipped: {exc}")
        return False


upgrade_database_once()


def welcome() -> None:
    """First open: name + daily targets with sensible defaults."""
    st.markdown('<span class="ct-tag">First open · 10-second setup</span>'
                '<div class="ct-hero">Know what\'s inside every pack &amp; plate.</div>'
                '<div class="ct-sub">Type a biscuit pack, namkeen or home-cooked meal. We work out '
                'calories, protein, sugar and fat for the exact amount you ate.</div>',
                unsafe_allow_html=True)
    d = db.DEFAULT_GOALS
    with st.form("welcome", border=False):
        with st.container(border=True, key="card_name"):
            st.markdown('<span class="ct-label">1. What should we call you?</span>', unsafe_allow_html=True)
            name = st.text_input("Your name", placeholder="e.g. Meera", max_chars=40,
                                 label_visibility="collapsed")
            st.caption("No password or email needed.")
        with st.container(border=True, key="card_targets"):
            st.markdown(theme.label("2. Your daily targets", "Pre-filled"), unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            kcal = c1.number_input("Calories (kcal)", 800, 6000, d["kcal_day"], step=50)
            protein = c2.number_input("Protein goal (g)", 10, 300, d["protein_day"], step=5)
            sugar = c1.number_input("Sugar limit (g max)", 5, 200, d["sugar_max_day"], step=5)
            fat = c2.number_input("Fat limit (g max)", 10, 300, d["fat_max_day"], step=5)
            st.caption("You can change these later in History & Goals.")
        start = st.form_submit_button("Start logging →", type="primary", use_container_width=True)
    if not start:
        return
    if not clean_name(name):
        st.warning("Please type a name first.")
        return
    user = clean_name(name)
    targets = (kcal, protein, sugar, fat)
    try:
        # A returning name keeps its own goals unless they changed the numbers here.
        if not db.has_goals(user) or targets != tuple(d.values()):
            db.set_goals(user, *targets)
    except Exception as exc:
        st.error(f"Couldn't reach the database right now. Please try again.\n\n({exc})")
        return
    st.session_state["user"] = user
    st.session_state["display_name"] = name.strip()
    st.rerun()


# Who is this? Session first, then ?user= in the link (so a bookmark or refresh keeps it).
if "user" not in st.session_state and clean_name(st.query_params.get("user", "")):
    st.session_state["user"] = clean_name(st.query_params["user"])
    st.session_state["display_name"] = st.query_params["user"].strip()

if "user" not in st.session_state:
    welcome()
    st.stop()

st.query_params["user"] = st.session_state["display_name"]

today_page = st.Page("views/today.py", title="Today", icon=":material/today:", default=True)
add_page = st.Page("views/add_food.py", title="Add food", icon=":material/add:")
history_page = st.Page("views/history.py", title="History & Goals", icon=":material/bar_chart:")
check_page = st.Page("views/setup_check.py", title="Setup check", icon=":material/build:")
current = st.navigation([today_page, add_page, history_page, check_page], position="hidden")

# Tab bar, drawn before the page because pages may stop early (CSS fixes it to the bottom)
with st.container(key="bottomnav"):
    left, right = st.columns(2)
    for col, page, key in ((left, today_page, "today"), (right, history_page, "history")):
        with col.container(key="nav_active" if current.title == page.title else f"nav_{key}"):
            st.page_link(page, label=page.title, icon=page.icon, use_container_width=True)

current.run()
