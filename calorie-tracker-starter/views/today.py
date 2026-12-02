"""Today screen: totals against goals as progress bars, and the day's entries with delete."""
import streamlit as st

from services import db
from services.ui import amount_text, current_user, today_ist

user = current_user()
st.title(f"Hi, {st.session_state['display_name'].split()[0].title()} 👋")

if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")

today = today_ist()
day = st.date_input("Day", value=today, max_value=today, format="DD/MM/YYYY",
                    label_visibility="collapsed")

try:
    goals = db.get_goals(user)
    logs = db.logs_for_day(user, day)
except Exception as exc:
    st.error(f"Couldn't reach the database right now. Please try again in a moment.\n\n({exc})")
    st.stop()


def total(column: str) -> float:
    return sum(float(log[column] or 0) for log in logs)


kcal, protein, sugar, fat = total("kcal"), total("protein_g"), total("sugar_g"), total("fat_g")
carbs = total("carbs_g")
kcal_goal = float(goals["kcal_day"])

# Calories: the headline number
left = kcal_goal - kcal
c1, c2 = st.columns(2)
c1.metric("Eaten", f"{kcal:,.0f} kcal")
c2.metric("Left" if left >= 0 else "Over", f"{abs(left):,.0f} kcal",
          delta=None if left >= 0 else "over your goal", delta_color="inverse")
st.progress(min(kcal / kcal_goal, 1.0) if kcal_goal else 0.0,
            text=f"Calories: {kcal:,.0f} of {kcal_goal:,.0f}")


def bar(label: str, value: float, goal: float, kind: str) -> None:
    """kind 'target' = aim to reach it (protein); 'limit' = stay under it (sugar, fat)."""
    goal = float(goal)
    text = f"{label}: {value:.0f} g of {goal:.0f} g" + (" target" if kind == "target" else " limit")
    st.progress(min(value / goal, 1.0) if goal else 0.0, text=text)
    if kind == "limit" and value > goal:
        st.caption(f":red[Over the {label.lower()} limit by {value - goal:.0f} g]")
    if kind == "target" and value >= goal:
        st.caption(f":green[{label} target reached]")


bar("Protein", protein, goals["protein_day"], "target")
bar("Sugar", sugar, goals["sugar_max_day"], "limit")
bar("Fat", fat, goals["fat_max_day"], "limit")
st.caption(f"Carbs: {carbs:.0f} g. Goals use the defaults for now; you'll be able to change them soon.")

if st.button("➕ Add food", type="primary", use_container_width=True):
    st.switch_page("views/add_food.py")

st.subheader("Today's entries" if day == today else f"Entries on {day:%d %b}")
if not logs:
    st.info("Nothing logged yet. Tap **Add food** to log your first item.")
for log in logs:
    with st.container(border=True):
        info, cal, remove = st.columns([6, 3, 1], vertical_alignment="center")
        brand = (log.get("brand") or "").strip()
        name = log["name"] if not brand or brand.lower() in log["name"].lower() else f"{brand} {log['name']}"
        amount = amount_text(float(log["quantity"]), log["unit_name"], float(log["grams_eaten"]),
                             bool(log.get("is_liquid")))
        info.markdown(f"**{name}**  \n{amount}")
        cal.markdown(f"**{float(log['kcal'] or 0):.0f} kcal**  \nP {float(log['protein_g'] or 0):.1f} g")
        if remove.button("🗑️", key=f"del_{log['log_id']}", help="Delete this entry"):
            db.delete_log(user, log["log_id"])
            st.session_state["flash"] = f"Deleted {name}"
            st.rerun()
