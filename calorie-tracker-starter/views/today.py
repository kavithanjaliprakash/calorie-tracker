"""Today: calorie ring + protein / sugar / fat rings, entries grouped by meal with edit, delete and undo."""
import datetime as dt

import streamlit as st

from services import db, theme
from services.theme import esc
from services.ui import (MEALS, amount_text, current_user, food_by_id, food_emoji, meal_of, order_units,
                         today_ist, unit_options)

user = current_user()
today = today_ist()
day: dt.date = st.session_state.setdefault("day", today)
if day > today:
    day = st.session_state["day"] = today

if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")

# ---------------------------------------------------------------- header: day switcher + avatar
first_name = st.session_state["display_name"].split()[0].title()
c_prev, c_day, c_next, c_me = st.columns([1, 4, 1, 1.3], vertical_alignment="center")
with c_prev.container(key="daynav_prev"):
    if st.button("", icon=":material/chevron_left:", key="day_prev", help="Previous day"):
        st.session_state["day"] = day - dt.timedelta(days=1)
        st.rerun()
when = "Today" if day == today else "Yesterday" if day == today - dt.timedelta(days=1) else f"{day:%A}"
c_day.markdown(f'<div style="text-align:center;line-height:1.2"><b>{when}</b><br>'
               f'<span class="ct-small">{day.day} {day:%B}</span></div>', unsafe_allow_html=True)
with c_next.container(key="daynav_next"):
    if st.button("", icon=":material/chevron_right:", key="day_next", help="Next day", disabled=day >= today):
        st.session_state["day"] = day + dt.timedelta(days=1)
        st.rerun()
with c_me.container(key="avatar"):
    with st.popover(first_name[:1].upper(), help="Your profile"):
        st.markdown(f"Logging as **{esc(st.session_state['display_name'])}**")
        st.caption("Switch name to log for someone else. Your entries stay saved under your name.")
        if st.button("Switch name", width="stretch"):
            for key in ("user", "display_name", "day", "undo"):
                st.session_state.pop(key, None)
            st.query_params.clear()
            st.rerun()

st.markdown(f'<div class="ct-hello" style="margin-top:6px">Hi, {esc(first_name)}</div>', unsafe_allow_html=True)

try:
    goals = db.get_goals(user)
    logs = db.logs_for_day(user, day)
except Exception as exc:
    st.error(f"Couldn't reach the database. Check your connection and pull to refresh.\n\n({exc})")
    st.stop()


def total(column: str) -> float:
    return sum(float(log[column] or 0) for log in logs)


kcal, goal = total("kcal"), float(goals["kcal_day"])
left = goal - kcal
mid = (f'<b style="font-size:2.1rem">{kcal:,.0f}</b><span>of {goal:,.0f} kcal</span>')
left_html = (f'<div class="ct-stat"><b style="color:{theme.OVER}">{-left:,.0f}</b><span>kcal over goal</span></div>'
             if left < 0 else
             f'<div class="ct-stat"><b style="color:{theme.KCAL}">{left:,.0f}</b><span>kcal left</span></div>')
st.markdown(
    '<div class="ct-card"><div class="ct-today">'
    + theme.ring(kcal, goal, theme.KCAL, 148, 14, mid)
    + f'<div>{left_html}'
    f'<div class="ct-stat"><b style="color:{theme.CARBS}">{total("carbs_g"):,.0f} g</b><span>carbs</span></div>'
    f'<div class="ct-stat" style="margin-bottom:0"><b>{len(logs)}</b>'
    f'<span>item{"s" if len(logs) != 1 else ""} logged</span></div></div></div>'
    '<div class="ct-macros">'
    + theme.macro("Protein", total("protein_g"), goals["protein_day"], theme.PROTEIN, "target")
    + theme.macro("Sugar", total("sugar_g"), goals["sugar_max_day"], theme.SUGAR, "limit")
    + theme.macro("Fat", total("fat_g"), goals["fat_max_day"], theme.FAT, "limit")
    + '</div></div>', unsafe_allow_html=True)

# ---------------------------------------------------------------- undo after a delete
if undo := st.session_state.get("undo"):
    with st.container(key="card_undo"):
        u1, u2 = st.columns([3, 1.2], vertical_alignment="center")
        u1.markdown(f"Deleted **{esc(undo['label'])}**")
        if u2.button("Undo", key="undo_btn", width="stretch"):
            db.restore_log(undo["row"])
            st.session_state.pop("undo", None)
            st.session_state["flash"] = f"Restored {undo['label']}"
            st.rerun()

# ---------------------------------------------------------------- entries by meal
if not logs:
    st.markdown('<div class="ct-card" style="text-align:center;padding:26px 18px">'
                '<div style="font-size:2.2rem">🍽️</div><b>Nothing logged yet</b>'
                '<div class="ct-sub">Tap <b>Add food</b> and type what you ate, like “2 idlis” or '
                '“Chai”.</div></div>', unsafe_allow_html=True)


def display_name(row: dict) -> str:
    brand = (row.get("brand") or "").strip()
    name = row["name"].strip()
    return name if not brand or brand.lower() in name.lower() else f"{brand} {name}"


MEAL_COLOURS = {"Breakfast": theme.FAT, "Lunch": theme.PROTEIN, "Snacks": theme.SUGAR, "Dinner": theme.CARBS}
by_meal: dict[str, list] = {}
for log in logs:
    by_meal.setdefault(meal_of(log["eaten_at"]), []).append(log)

def close_editor() -> None:
    st.session_state.pop("editing", None)


@st.dialog("Edit entry", on_dismiss=close_editor)
def edit_entry(log: dict, name: str) -> None:
    """Bottom-sheet style editor: change the amount, or delete the entry."""
    liquid = bool(log.get("is_liquid"))
    emoji, tint = food_emoji(log)
    st.markdown(theme.food_row(emoji, tint, name, f"{float(log['kcal'] or 0):,.0f} kcal now"),
                unsafe_allow_html=True)
    food = food_by_id(log["food_id"])
    options = unit_options(food)
    units = order_units(options, liquid)
    current = log["unit_name"] if log["unit_name"] in units else units[0]
    new_unit = st.selectbox("Unit", units, index=units.index(current), key=f"eu_{log['log_id']}")
    is_measure = new_unit in ("g", "ml")
    new_qty = st.number_input(
        "Amount", min_value=1.0 if is_measure else 0.25,
        value=float(log["quantity"]) if new_unit == log["unit_name"] else (100.0 if is_measure else 1.0),
        step=10.0 if is_measure else 0.5, format="%g", key=f"eq_{log['log_id']}_{new_unit}")
    grams = db.grams_for(new_qty, new_unit, options)
    st.caption(f"= {amount_text(new_qty, new_unit, grams, liquid)} · "
               f"{db.nutrition_for(food, grams)['kcal']:,.0f} kcal")
    if st.button("Save amount", key=f"es_{log['log_id']}", type="primary", width="stretch"):
        db.update_log(user, log["log_id"], new_qty, new_unit)
        close_editor()
        st.session_state["flash"] = f"Updated {name}"
        st.rerun()
    if st.button("Delete entry", icon=":material/delete:", key=f"del_{log['log_id']}", width="stretch"):
        row = db.delete_log(user, log["log_id"])
        close_editor()
        if row:
            st.session_state["undo"] = {"row": row, "label": name}
        st.rerun()


for meal, _, _ in MEALS:
    rows = by_meal.get(meal)
    if not rows:
        continue
    st.markdown(theme.section(meal, f"{sum(float(r['kcal'] or 0) for r in rows):,.0f} kcal", MEAL_COLOURS[meal]),
                unsafe_allow_html=True)
    for log in rows:
        name = display_name(log)
        liquid = bool(log.get("is_liquid"))
        emoji, tint = food_emoji(log)
        amount = amount_text(float(log["quantity"]), log["unit_name"], float(log["grams_eaten"]), liquid)
        detail = f"{amount} · {float(log['protein_g'] or 0):.1f} g protein"
        with st.container(key=f"entry_{log['log_id']}"):
            st.markdown(theme.food_row(emoji, tint, name, detail, float(log["kcal"] or 0), chevron=True),
                        unsafe_allow_html=True)
            # Invisible button stretched over the whole row (theme.py): tap anywhere on it to edit.
            if st.button(f"Edit {name}", key=f"open_{log['log_id']}"):
                st.session_state["editing"] = log["log_id"]

# The edit sheet stays open across its own reruns until Save, Delete or dismiss clears "editing".
editing = next((log for log in logs if log["log_id"] == st.session_state.get("editing")), None)
if editing:
    edit_entry(editing, display_name(editing))
elif "editing" in st.session_state:
    close_editor()  # entry gone (deleted elsewhere / another day)

# ---------------------------------------------------------------- floating Add food
with st.container(key="fab"):
    if st.button("Add food", icon=":material/add:", type="primary", key="add_food_btn"):
        st.session_state.pop("undo", None)
        st.switch_page("views/add_food.py")
