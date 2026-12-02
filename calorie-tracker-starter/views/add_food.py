"""Add food: type a food -> pick from the top 5 matches -> choose the amount -> log it."""
import streamlit as st

from services import db
from services.liquids import unit_label
from services.ui import SOURCE_LABELS, amount_text, current_user, food_label, search, unit_options

user = current_user()
st.title("Add food")

query = st.text_input("What did you eat?", placeholder="e.g. Lay's Magic Masala, idli, dal tadka")
query = " ".join(query.split())
if not query:
    st.caption("Packaged foods and drinks come from Open Food Facts; home dishes and drinks "
               "from the Indian Nutrient Databank.")
    st.stop()

try:
    foods = search(query)
except Exception as exc:
    st.error(f"Search isn't working right now. Please try again in a moment.\n\n({exc})")
    st.stop()

if not foods:
    st.warning("No match found. Try another spelling, the brand name, or a simpler dish name "
               "(e.g. 'dal' instead of 'mom's dal'). Logging from a photo is coming next.")
    st.stop()

pick = st.radio("Pick the closest match", range(len(foods)), format_func=lambda i: food_label(foods[i]),
                key=f"pick_{query.lower()}")
food = foods[pick]

st.divider()
liquid = bool(food.get("is_liquid"))
options = unit_options(food)
units = list(options)
unit = st.selectbox("Unit", units, index=units.index(db.default_unit(options)),
                    format_func=lambda u: unit_label(u, options[u], liquid),
                    key=f"unit_{food['food_id']}")
if unit == "g":
    quantity = st.number_input("How many grams?", min_value=1.0, value=100.0, step=10.0,
                               key=f"qty_{food['food_id']}_g")
elif unit == "ml":
    quantity = st.number_input("How many ml?", min_value=10.0, value=200.0, step=50.0,
                               key=f"qty_{food['food_id']}_ml")
else:
    quantity = st.number_input("How many?", min_value=0.25, value=1.0, step=0.5,
                               key=f"qty_{food['food_id']}_{unit}")

grams = db.grams_for(quantity, unit, options)
n = db.nutrition_for(food, grams)

st.markdown(f"**{amount_text(quantity, unit, grams, liquid)}**")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Calories", f"{n['kcal']:.0f}")
c2.metric("Protein", f"{n['protein_g']:.1f} g")
c3.metric("Fat", f"{n['fat_g']:.1f} g")
c4.metric("Sugar", f"{n['sugar_g']:.1f} g")
st.caption(f"Carbs {n['carbs_g']:.1f} g · Source: {SOURCE_LABELS.get(food['source'], food['source'])}")
if food["source"] == "indb":
    st.caption("For dishes the databank lists only added sugar, so natural sugar isn't counted.")
if not food.get("verified"):
    st.caption(":orange[The calories on this label don't quite match its protein, carbs and fat, "
               "so these numbers may be a little off.]")

if st.button("Log it", type="primary", use_container_width=True):
    try:
        db.add_log(user, food, quantity, unit)
    except Exception as exc:
        st.error(f"Couldn't save that. Please try again.\n\n({exc})")
        st.stop()
    st.session_state["flash"] = f"Logged {amount_text(quantity, unit, grams, liquid)} · {n['kcal']:.0f} kcal"
    st.switch_page("views/today.py")
