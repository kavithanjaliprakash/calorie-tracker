"""Today: intake vs goals (striped bars when over a limit), the day's entries with edit / delete / undo."""
import datetime as dt

import streamlit as st

from services import db, theme
from services.theme import esc
from services.ui import amount_text, current_user, food_by_id, order_units, today_ist, unit_options

user = current_user()
today = today_ist()
day: dt.date = st.session_state.setdefault("day", today)
if day > today:
    day = st.session_state["day"] = today

if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")

# ---------------------------------------------------------------- header: date, greeting, name chip
c_prev, c_date, c_next, c_name = st.columns([1, 5, 1, 3], vertical_alignment="center")
if c_prev.button("‹", key="day_prev", help="Previous day"):
    st.session_state["day"] = day - dt.timedelta(days=1)
    st.rerun()
c_date.markdown(f'<span class="ct-label">{"Today · " if day == today else ""}{day:%a, %d %b}</span>',
                unsafe_allow_html=True)
if c_next.button("›", key="day_next", help="Next day", disabled=day >= today):
    st.session_state["day"] = day + dt.timedelta(days=1)
    st.rerun()
first_name = st.session_state["display_name"].split()[0].title()
with c_name.popover(f"{first_name} · Edit", use_container_width=True):
    st.write(f"Logging as **{esc(st.session_state['display_name'])}**")
    st.caption("Switching name shows that person's log. Your entries stay saved under your name.")
    if st.button("Switch name", use_container_width=True):
        for key in ("user", "display_name", "day", "undo"):
            st.session_state.pop(key, None)
        st.query_params.clear()
        st.rerun()
st.markdown(f'<div class="ct-hello">Hi, {esc(first_name)}</div>', unsafe_allow_html=True)

try:
    goals = db.get_goals(user)
    logs = db.logs_for_day(user, day)
except Exception as exc:
    st.error(f"Couldn't reach the database right now. Please try again in a moment.\n\n({exc})")
    st.stop()


def total(column: str) -> float:
    return sum(float(log[column] or 0) for log in logs)


kcal = total("kcal")
kcal_goal = float(goals["kcal_day"])
left = kcal_goal - kcal
items = f"{len(logs)} item{'s' if len(logs) != 1 else ''}"

st.markdown(
    '<div class="ct-card">'
    + theme.label("Today's intake vs goal" if day == today else "Intake vs goal", items)
    + '<div class="ct-row" style="margin:10px 0 2px">'
    f'<span class="ct-big">{kcal:,.0f} <small>kcal eaten</small></span>'
    f'<span class="ct-label" style="color:{theme.OVER if left < 0 else "inherit"}">'
    f'{abs(left):,.0f} {"over" if left < 0 else "left"}</span></div>'
    + theme.macro_bar("Calories", kcal, kcal_goal, "kcal", "budget")
    + theme.macro_bar("Protein", total("protein_g"), goals["protein_day"], "g", "target")
    + theme.macro_bar("Sugar", total("sugar_g"), goals["sugar_max_day"], "g", "limit")
    + theme.macro_bar("Fat", total("fat_g"), goals["fat_max_day"], "g", "limit")
    + f'<hr><span class="ct-label">Carbs {total("carbs_g"):,.0f} g</span></div>',
    unsafe_allow_html=True)

# ---------------------------------------------------------------- undo after a delete
if undo := st.session_state.get("undo"):
    with st.container(border=True, key="card_undo"):
        u1, u2 = st.columns([3, 1], vertical_alignment="center")
        u1.markdown(f"Removed **{esc(undo['label'])}**")
        if u2.button("Undo", key="undo_btn", use_container_width=True):
            db.restore_log(undo["row"])
            st.session_state.pop("undo", None)
            st.session_state["flash"] = f"Put back {undo['label']}"
            st.rerun()

# ---------------------------------------------------------------- entries
st.markdown(theme.label("Today's entries" if day == today else f"Entries on {day:%d %b}",
                        "✎ to change amount" if logs else ""), unsafe_allow_html=True)
if not logs:
    st.markdown('<div class="ct-card" style="text-align:center;padding:22px 16px">'
                '<div style="font-size:1.8rem">🍽️</div><b>Nothing logged yet</b>'
                '<div class="ct-sub">Tap <b>Add food</b> and type what you ate, like "2 idlis" or '
                '"Parle-G".</div></div>', unsafe_allow_html=True)


def display_name(row: dict) -> str:
    brand = (row.get("brand") or "").strip()
    name = row["name"].strip()
    return name if not brand or brand.lower() in name.lower() else f"{brand} {name}"


for log in logs:
    name = display_name(log)
    liquid = bool(log.get("is_liquid"))
    amount = amount_text(float(log["quantity"]), log["unit_name"], float(log["grams_eaten"]), liquid)
    with st.container(key=f"entry_{log['log_id']}"):
        info, chip, edit, remove = st.columns([6, 2.6, 1.2, 1.2], vertical_alignment="center", gap="small")
        info.markdown(
            f'<div class="ct-entry"><div class="n">{esc(name)}</div>'
            f'<div class="d"><u>{esc(amount)}</u> · {float(log["sugar_g"] or 0):.1f}g sugar · '
            f'{float(log["protein_g"] or 0):.1f}g P</div></div>', unsafe_allow_html=True)
        chip.markdown(f'<span class="ct-chip">{float(log["kcal"] or 0):,.0f} kcal</span>',
                      unsafe_allow_html=True)
        with edit.popover("", icon=":material/edit:", help="Change amount"):
            food = food_by_id(log["food_id"])
            options = unit_options(food)
            units = order_units(options, liquid)
            current = log["unit_name"] if log["unit_name"] in units else units[0]
            new_unit = st.selectbox("Unit", units, index=units.index(current), key=f"eu_{log['log_id']}")
            is_measure = new_unit in ("g", "ml")
            new_qty = st.number_input("Amount", min_value=1.0 if is_measure else 0.25,
                                      value=float(log["quantity"]) if new_unit == log["unit_name"]
                                      else (100.0 if is_measure else 1.0),
                                      step=10.0 if is_measure else 0.5, format="%g",
                                      key=f"eq_{log['log_id']}_{new_unit}")
            if st.button("Save", key=f"es_{log['log_id']}", type="primary", use_container_width=True):
                db.update_log(user, log["log_id"], new_qty, new_unit)
                st.session_state["flash"] = f"Updated {name}"
                st.rerun()
        if remove.button("", icon=":material/delete:", key=f"del_{log['log_id']}", help="Delete this entry"):
            row = db.delete_log(user, log["log_id"])
            if row:
                st.session_state["undo"] = {"row": row, "label": name}
            st.rerun()

# ---------------------------------------------------------------- floating Add food
with st.container(key="fab"):
    if st.button("＋  Add food", type="primary", use_container_width=True, key="add_food_btn"):
        st.session_state.pop("undo", None)
        st.switch_page("views/add_food.py")
