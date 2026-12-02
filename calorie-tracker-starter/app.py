"""AI Calorie Tracker: app entry point.

Asks for a name on first open (no login), then shows the pages:
Today (totals vs goals + today's entries) and Add food (search -> confirm -> log).

Run locally:  python -m streamlit run app.py
"""
import streamlit as st

from services import db
from services.ui import clean_name

st.set_page_config(page_title="Calorie Tracker", page_icon="🥗", layout="centered")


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


def ask_for_name() -> None:
    """Welcome screen: the name identifies this person's logs. Kept in the session and the link."""
    st.title("🥗 Calorie Tracker")
    st.write("Log what you eat by name, in the amounts you actually had, "
             "and see your day against your goals.")
    with st.form("welcome"):
        name = st.text_input("What should we call you?", placeholder="e.g. Kavitha", max_chars=40)
        start = st.form_submit_button("Start", type="primary", use_container_width=True)
    if start:
        if clean_name(name):
            st.session_state["user"] = clean_name(name)
            st.session_state["display_name"] = name.strip()
            st.rerun()
        st.warning("Please type a name first.")
    st.caption("No sign-up. Use the same name each time to see your history; "
               "bookmark the page after you start and it will remember you.")


# Who is this? Session first, then the ?user= in the link (so a bookmark or refresh keeps it).
if "user" not in st.session_state and clean_name(st.query_params.get("user", "")):
    st.session_state["user"] = clean_name(st.query_params["user"])
    st.session_state["display_name"] = st.query_params["user"].strip()

if "user" not in st.session_state:
    ask_for_name()
    st.stop()

st.query_params["user"] = st.session_state["display_name"]

with st.sidebar:
    st.write(f"Logging as **{st.session_state['display_name']}**")
    if st.button("Change name"):
        for key in ("user", "display_name"):
            st.session_state.pop(key, None)
        st.query_params.clear()
        st.rerun()

pages = {
    "": [
        st.Page("views/today.py", title="Today", icon="📊", default=True),
        st.Page("views/add_food.py", title="Add food", icon="➕"),
    ],
    "More": [st.Page("views/setup_check.py", title="Setup check", icon="🛠️")],
}
st.navigation(pages, position="top").run()
