"""History & goals: daily calories for the last week or month against the goal, and the goal settings."""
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
h1.markdown('<div class="ct-hello">History</div>', unsafe_allow_html=True)
period = h2.segmented_control("Period", ["Week", "Month"], default="Week", key="hist_period",
                              label_visibility="collapsed", width="stretch") or "Week"
days = 7 if period == "Week" else 30

try:
    goals = db.get_goals(user)
    rows = db.daily_totals(user, today - dt.timedelta(days=days - 1), today)
except Exception as exc:
    st.error(f"Couldn't reach the database. Check your connection and try again.\n\n({exc})")
    st.stop()

goal = float(goals["kcal_day"])
kcal = [float(r["kcal"]) for r in rows]
dates = [r["day"] for r in rows]
logged = [k for k, r in zip(kcal, rows) if int(r["entries"]) > 0]
over_days = sum(k > goal for k in kcal)
on_track = sum(0 < k <= goal for k in kcal)
avg = sum(logged) / len(logged) if logged else 0


def chip(value: str, label: str, colour: str) -> str:
    return (f'<div class="ct-tile" style="background:{theme.TINT[colour]}"><b style="color:{colour}">{value}</b>'
            f'<span>{label}</span></div>')


st.markdown(
    '<div class="ct-tiles" style="grid-template-columns:repeat(3,1fr);margin:10px 0 8px">'
    + chip(f"{avg:,.0f}", "avg kcal a day", theme.KCAL)
    + chip(str(on_track), f"day{'s' if on_track != 1 else ''} within goal", theme.PROTEIN)
    + chip(str(over_days), f"day{'s' if over_days != 1 else ''} over goal", theme.OVER)
    + '</div>', unsafe_allow_html=True)

labels = [("Today" if d == today else d.strftime("%a")) if days == 7 else str(d.day) for d in dates]
over = [k > goal for k in kcal]
fig = go.Figure(go.Bar(
    x=labels, y=kcal,
    text=[f"{k:,.0f}" if k else "" for k in kcal] if days == 7 else None,
    textposition="outside", cliponaxis=False,
    textfont=dict(family="Figtree, sans-serif", size=11, color=theme.MUTED),
    marker=dict(color=[theme.OVER if o else theme.KCAL for o in over], cornerradius=8,
                pattern=dict(shape=["/" if o else "" for o in over], fgcolor="#FFFFFF", size=6, solidity=0.3)),
    hovertemplate="%{x}: %{y:,.0f} kcal<extra></extra>",
))
fig.add_hline(y=goal, line_dash="dot", line_color=theme.INK, line_width=1.5,
              annotation_text=f"Goal {goal:,.0f}", annotation_position="top left",
              annotation_font=dict(family="Figtree, sans-serif", size=11, color=theme.INK))
fig.update_layout(
    height=250, margin=dict(l=2, r=2, t=24, b=2), bargap=0.35 if days == 7 else 0.2,
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
    font=dict(family="Figtree, sans-serif", color=theme.INK, size=12),
    yaxis=dict(visible=False, range=[0, max(kcal + [goal]) * 1.2]),
    xaxis=dict(tickfont=dict(size=11, color=theme.MUTED), fixedrange=True), dragmode=False,
)
with st.container(key="card_chart"):
    st.markdown(f"**Calories, last {days} days**")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.markdown(f'<span class="ct-small"><span class="ct-dot" style="background:{theme.KCAL}"></span>Within goal'
                f'&nbsp;&nbsp;<span class="ct-dot" style="background:{theme.OVER}"></span>Over goal</span>',
                unsafe_allow_html=True)

# ---------------------------------------------------------------- goal settings
st.markdown('<div class="ct-hello" style="font-size:1.35rem;margin:22px 0 6px">Daily goals</div>',
            unsafe_allow_html=True)
with st.container(key="card_goals"), st.form("goals", border=False):
    c1, c2 = st.columns(2)
    kcal_day = c1.number_input("🔥 Calories (kcal)", 800, 6000, int(goals["kcal_day"]), step=50)
    protein = c2.number_input("💪 Protein goal (g)", 10, 300, int(goals["protein_day"]), step=5)
    sugar = c1.number_input("🍬 Sugar limit (g)", 5, 200, int(goals["sugar_max_day"]), step=5)
    fat = c2.number_input("🧈 Fat limit (g)", 10, 300, int(goals["fat_max_day"]), step=5)
    if st.form_submit_button("Save goals", type="primary", width="stretch"):
        db.set_goals(user, kcal_day, protein, sugar, fat)
        st.session_state["flash"] = "Goals saved"
        st.rerun()
