"""History & Goals: daily calories for the last week or month against the goal, and the goal settings."""
import datetime as dt

import plotly.graph_objects as go
import streamlit as st

from services import db, theme
from services.ui import current_user, today_ist

user = current_user()
today = today_ist()

if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")

h1, h2 = st.columns([3, 2], vertical_alignment="center")
h1.markdown('<div class="ct-hello" style="font-size:1.45rem">History &amp; Goals</div>'
            '<span class="ct-label">Daily and weekly trends</span>', unsafe_allow_html=True)
period = h2.segmented_control("Period", ["Week", "Month"], default="Week", key="hist_period",
                              label_visibility="collapsed") or "Week"
days = 7 if period == "Week" else 30

try:
    goals = db.get_goals(user)
    rows = db.daily_totals(user, today - dt.timedelta(days=days - 1), today)
except Exception as exc:
    st.error(f"Couldn't reach the database right now. Please try again in a moment.\n\n({exc})")
    st.stop()

goal = float(goals["kcal_day"])
kcal = [float(r["kcal"]) for r in rows]
dates = [r["day"] for r in rows]
logged = [k for k, r in zip(kcal, rows) if int(r["entries"]) > 0]
over_days = sum(k > goal for k in kcal)
avg = sum(logged) / len(logged) if logged else 0

st.markdown(
    '<div class="ct-card">'
    + theme.label(f"{days}-day calorie trend", f"{over_days} day{'s' if over_days != 1 else ''} over goal")
    + '<div class="ct-row" style="margin-top:8px">'
    f'<span class="ct-big" style="font-size:1.6rem">{avg:,.0f} <small>kcal / day avg</small></span>'
    f'<span class="ct-label">{len(logged)} of {days} days logged</span></div></div>',
    unsafe_allow_html=True)

labels = [("Today" if d == today else d.strftime("%a" if days == 7 else "%d")) for d in dates]
over = [k > goal for k in kcal]
fig = go.Figure(go.Bar(
    x=labels, y=kcal,
    text=[f"{k:,.0f}" if k else "" for k in kcal] if days == 7 else None,
    textposition="outside", cliponaxis=False,
    marker=dict(color=["#FFFFFF" if o else theme.INK for o in over],
                line=dict(color=[theme.OVER if o else theme.INK for o in over], width=1.5),
                pattern=dict(shape=["/" if o else "" for o in over], fgcolor=theme.OVER, size=7, solidity=0.4)),
    hovertemplate="%{x}: %{y:,.0f} kcal<extra></extra>",
))
fig.add_hline(y=goal, line_dash="dash", line_color=theme.INK, line_width=1.5,
              annotation_text=f"Goal {goal:,.0f} kcal", annotation_position="top left",
              annotation_font=dict(family="JetBrains Mono, monospace", size=11, color=theme.INK))
fig.update_layout(
    height=260, margin=dict(l=4, r=4, t=26, b=4), bargap=0.3 if days == 7 else 0.15,
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
    font=dict(family="Inter, sans-serif", color=theme.INK, size=12),
    yaxis=dict(visible=False, range=[0, max(kcal + [goal]) * 1.18]),
    xaxis=dict(tickfont=dict(family="JetBrains Mono, monospace", size=11), fixedrange=True),
    dragmode=False,
)
with st.container(border=True, key="card_chart"):
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown('<div class="ct-row"><span class="ct-label">■ On track</span>'
                f'<span class="ct-label" style="color:{theme.OVER}">▨ Over goal</span></div>',
                unsafe_allow_html=True)

# ---------------------------------------------------------------- goal settings
with st.form("goals", border=True):
    st.markdown(theme.label("Daily goal settings", "Updates Today's bars"), unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    kcal_day = c1.number_input("Daily calories (kcal)", 800, 6000, int(goals["kcal_day"]), step=50)
    protein = c2.number_input("Protein target (g)", 10, 300, int(goals["protein_day"]), step=5)
    sugar = c1.number_input("Sugar limit (g max)", 5, 200, int(goals["sugar_max_day"]), step=5)
    fat = c2.number_input("Fat limit (g max)", 10, 300, int(goals["fat_max_day"]), step=5)
    if st.form_submit_button("Save daily goals", type="primary", use_container_width=True):
        db.set_goals(user, kcal_day, protein, sugar, fat)
        st.session_state["flash"] = "Goals saved"
        st.rerun()
