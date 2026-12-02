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
    plates = "".join(
        f'<span class="ct-emoji" style="background:{tint};width:48px;height:48px;font-size:1.5rem">{e}</span>'
        for e, tint in (("☕", theme.TINT[theme.CARBS]), ("🍚", theme.TINT[theme.KCAL]),
                        ("🍪", theme.TINT[theme.FAT]), ("🍛", theme.TINT[theme.SUGAR]),
                        ("🥭", theme.TINT[theme.PROTEIN])))
    st.markdown(f'<div style="display:flex;gap:8px;margin-top:8px">{plates}</div>'
                '<div class="ct-hero">Know what\'s inside every pack and plate</div>'
                '<div class="ct-sub">Type a biscuit pack, a namkeen or a home-cooked meal. You see calories, '
                'protein, sugar and fat for the exact amount you ate.</div>', unsafe_allow_html=True)
    d = db.DEFAULT_GOALS
    with st.form("welcome", border=False):
        with st.container(key="card_name"):
            st.markdown("**What should we call you?**")
            name = st.text_input("Your name", placeholder="Your first name", max_chars=40,
                                 label_visibility="collapsed")
            st.caption("No password or email needed.")
        with st.container(key="card_targets"):
            st.markdown("**Your daily targets**")
            st.caption("Sensible defaults to start with. You can change them any time in History & goals.")
            c1, c2 = st.columns(2)
            kcal = c1.number_input("🔥 Calories (kcal)", 800, 6000, d["kcal_day"], step=50)
            protein = c2.number_input("💪 Protein goal (g)", 10, 300, d["protein_day"], step=5)
            sugar = c1.number_input("🍬 Sugar limit (g)", 5, 200, d["sugar_max_day"], step=5)
            fat = c2.number_input("🧈 Fat limit (g)", 10, 300, d["fat_max_day"], step=5)
        start = st.form_submit_button("Start logging", type="primary", width="stretch")
    if not start:
        return
    if not clean_name(name):
        st.warning("Type your name to start.")
        return
    user = clean_name(name)
    targets = (kcal, protein, sugar, fat)
    try:
        # A returning name keeps its own goals unless they changed the numbers here.
        if not db.has_goals(user) or targets != tuple(d.values()):
            db.set_goals(user, *targets)
    except Exception as exc:
        st.error(f"Couldn't reach the database. Check your connection and try again.\n\n({exc})")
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

today_page = st.Page("views/today.py", title="Today", icon=":material/donut_large:", default=True)
add_page = st.Page("views/add_food.py", title="Add food", icon=":material/add:")
history_page = st.Page("views/history.py", title="History & goals", icon=":material/bar_chart:")
check_page = st.Page("views/setup_check.py", title="Setup check", icon=":material/build:")
current = st.navigation([today_page, add_page, history_page, check_page], position="hidden")

# Tab bar, drawn before the page because pages may stop early (CSS fixes it to the bottom)
with st.container(key="bottomnav"):
    left, right = st.columns(2)
    for col, page, key in ((left, today_page, "today"), (right, history_page, "history")):
        with col.container(key="nav_active" if current.title == page.title else f"nav_{key}"):
            st.page_link(page, label=page.title, icon=page.icon, width="stretch")

current.run()
