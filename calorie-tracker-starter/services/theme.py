"""Look and feel from the prototype: ink outlines, offset shadows, mono labels, striped over-limit bars.

inject() adds the CSS once per page; the html helpers build the read-only cards. Anything a user
can type ends up in these strings, so it always goes through esc().
"""
from __future__ import annotations

import html

import streamlit as st

INK = "#141414"
PAPER = "#FAF7F2"
GOOD = "#2F9E62"
OVER = "#D64545"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');
:root {{ --ink:{INK}; --paper:{PAPER}; --muted:#6B6760; --good:{GOOD}; --over:{OVER}; }}
html, body, .stApp, .stMarkdown, button, input, textarea {{ font-family:'Inter', system-ui, sans-serif; }}
.stApp {{ background:var(--paper); }}
.block-container {{ max-width:480px; padding:1.25rem 1rem 9rem; }}
header[data-testid="stHeader"] {{ background:transparent; height:0; }}
[data-testid="stToolbar"], [data-testid="stDecoration"] {{ display:none; }}
h1, h2, h3 {{ font-family:'Inter', sans-serif; letter-spacing:-0.02em; }}

/* keep rows side by side on phones (Streamlit stacks columns under 640 px by default) */
[data-testid="stHorizontalBlock"] {{ flex-wrap:nowrap !important; gap:.5rem !important; }}
[data-testid="stColumn"] {{ min-width:0 !important; }}

/* small mono labels */
.ct-label {{ font-family:'JetBrains Mono', monospace; font-size:.7rem; letter-spacing:.08em;
             text-transform:uppercase; color:var(--muted); }}
.ct-row {{ display:flex; justify-content:space-between; align-items:baseline; gap:8px; }}
.ct-hello {{ font-size:1.65rem; font-weight:800; letter-spacing:-0.03em; margin:2px 0 0; line-height:1.15; }}
.ct-hero {{ font-size:1.7rem; font-weight:800; letter-spacing:-0.03em; line-height:1.15; margin:.4rem 0 .5rem; }}
.ct-sub {{ color:var(--muted); font-size:.92rem; line-height:1.45; }}
.ct-tag {{ display:inline-block; font-family:'JetBrains Mono', monospace; font-size:.66rem; letter-spacing:.06em;
           text-transform:uppercase; border:1.5px solid var(--ink); border-radius:6px; padding:2px 7px; background:#fff; }}

/* cards */
.ct-card {{ background:#fff; border:1.5px solid var(--ink); border-radius:16px; box-shadow:3px 3px 0 var(--ink);
            padding:14px 16px; margin:4px 0 16px; }}
.ct-card.dark {{ background:var(--ink); color:#fff; }}
.ct-card.dark .ct-label {{ color:#BDB8AF; }}
.ct-card hr {{ border:none; border-top:1px solid #E6E1D8; margin:10px 0; }}

/* macro bars */
.ct-macro {{ margin:10px 0 2px; }}
.ct-macro .name {{ font-weight:600; font-size:.92rem; }}
.ct-macro .val {{ font-family:'JetBrains Mono', monospace; font-size:.8rem; color:#3C3A36; }}
.ct-macro .val.over {{ color:var(--over); font-weight:600; text-decoration:underline; }}
.ct-bar {{ height:12px; border:1.5px solid var(--ink); border-radius:99px; background:#fff; overflow:hidden; margin-top:5px; }}
.ct-fill {{ height:100%; background:var(--ink); border-radius:99px; transition:width .4s ease; }}
.ct-fill.good {{ background:var(--good); }}
.ct-fill.over {{ background:repeating-linear-gradient(135deg, var(--over) 0 5px, #fff 5px 9px); }}
.ct-badge {{ font-family:'JetBrains Mono', monospace; font-size:.6rem; letter-spacing:.05em; border:1.3px solid currentColor;
             border-radius:5px; padding:1px 5px; margin-left:6px; vertical-align:2px; }}
.ct-badge.over {{ color:var(--over); }}
.ct-badge.good {{ color:var(--good); }}

/* calories headline */
.ct-big {{ font-size:2.1rem; font-weight:800; letter-spacing:-0.03em; line-height:1; }}
.ct-big small {{ font-size:.95rem; font-weight:600; color:var(--muted); letter-spacing:0; }}

/* nutrition tiles (dark card) */
.ct-tiles {{ display:grid; grid-template-columns:repeat(4,1fr); gap:8px; margin-top:12px; }}
.ct-tile {{ border:1px solid #4A4743; border-radius:10px; padding:7px 4px; text-align:center; }}
.ct-tile .k {{ font-family:'JetBrains Mono', monospace; font-size:.6rem; letter-spacing:.06em; color:#BDB8AF; }}
.ct-tile .v {{ font-family:'JetBrains Mono', monospace; font-weight:600; font-size:.95rem; margin-top:2px; }}

/* food card on confirm */
.ct-food {{ display:flex; gap:12px; align-items:center; }}
.ct-thumb {{ width:54px; height:54px; flex:none; border:1.5px solid var(--ink); border-radius:12px; display:flex;
             align-items:center; justify-content:center; font-size:1.6rem;
             background:repeating-linear-gradient(135deg,#F3EFE8 0 6px,#fff 6px 12px); }}
.ct-food .title {{ font-weight:700; font-size:1.05rem; line-height:1.25; }}
.ct-food .meta {{ color:var(--muted); font-size:.85rem; }}

/* bordered panels (st.container key card_*) and forms */
[class*="st-key-card_"], [data-testid="stForm"] {{ background:#fff; border:1.5px solid var(--ink) !important;
    border-radius:16px !important; box-shadow:3px 3px 0 var(--ink); }}
[class*="st-key-card_"] {{ padding:14px 16px; }}

/* entry cards (st.container with key entry_*) */
[class*="st-key-entry_"] {{ background:#fff; border:1.5px solid var(--ink) !important; border-radius:14px;
                            box-shadow:3px 3px 0 var(--ink); padding:10px 10px 10px 14px; margin-bottom:4px; }}
.ct-entry {{ padding:2px 0 6px; }}
[class*="st-key-entry_"] [data-testid="stMarkdownContainer"] {{ margin-bottom:0 !important; overflow:visible; }}
[class*="st-key-entry_"] [data-testid="stElementContainer"] {{ overflow:visible; }}
.ct-entry .n {{ font-weight:700; font-size:.95rem; line-height:1.25; }}
.ct-entry .d {{ font-family:'JetBrains Mono', monospace; font-size:.72rem; color:var(--muted); margin-top:3px; line-height:1.5; }}
.ct-entry .d u {{ text-decoration-style:dotted; text-underline-offset:3px; color:#3C3A36; }}
.ct-chip {{ display:inline-block; font-family:'JetBrains Mono', monospace; font-weight:600; font-size:.8rem;
            border:1.3px solid var(--ink); border-radius:8px; padding:4px 8px; background:#F6F3EE; white-space:nowrap; }}

/* buttons */
.stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button {{
    border:1.5px solid var(--ink); border-radius:12px; font-weight:600; box-shadow:2px 2px 0 var(--ink); }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"] {{
    background:var(--ink); color:#fff; padding:.75rem 1rem; font-size:1rem; }}
.stButton > button:active {{ transform:translate(2px,2px); box-shadow:none; }}
[class*="st-key-pick_"] button, [class*="st-key-recent_"] button {{ justify-content:flex-start; text-align:left; }}

/* inputs */
[data-baseweb="input"], [data-baseweb="select"] > div {{ border-radius:12px !important; }}
[data-testid="stNumberInput"] input {{ font-family:'JetBrains Mono', monospace; font-weight:600; text-align:center; }}

/* fixed bottom: Add Food button and tab bar */
.st-key-fab {{ position:fixed; left:50%; transform:translateX(-50%); bottom:74px; width:min(448px, calc(100% - 32px));
               z-index:1000; }}
.st-key-bottomnav {{ position:fixed; left:50%; transform:translateX(-50%); bottom:0; width:min(480px, 100%);
                     background:#fff; border-top:1.5px solid var(--ink); z-index:1000;
                     padding:6px 14px calc(8px + env(safe-area-inset-bottom)); }}
.st-key-bottomnav [data-testid="stPageLink"] a {{ justify-content:center; border-radius:12px; padding:6px 0; }}
.st-key-bottomnav [data-testid="stPageLink"] p {{ font-weight:600; font-size:.85rem; }}
.st-key-nav_active [data-testid="stPageLink"] a {{ border:1.5px solid var(--ink); background:#F6F3EE; }}
</style>
"""


def inject() -> None:
    st.html(CSS)


def esc(text) -> str:
    return html.escape(str(text if text is not None else ""))


def label(text: str, right: str = "") -> str:
    return (f'<div class="ct-row"><span class="ct-label">{esc(text)}</span>'
            f'<span class="ct-label">{esc(right)}</span></div>')


def macro_bar(name: str, value: float, goal: float, unit: str, kind: str) -> str:
    """kind: 'budget' (calories), 'target' (protein: aim to reach), 'limit' (sugar, fat: stay under)."""
    goal = float(goal) or 1.0
    share = min(value / goal, 1.0) * 100
    over = kind in ("limit", "budget") and value > goal
    reached = kind == "target" and value >= goal
    fill = "over" if over else ("good" if reached else "")
    badge = ('<span class="ct-badge over">OVER LIMIT</span>' if over and kind == "limit" else
             '<span class="ct-badge over">OVER</span>' if over else
             '<span class="ct-badge good">DONE</span>' if reached else "")
    title = {"limit": f"{name} limit", "target": name, "budget": name}[kind]
    return (f'<div class="ct-macro"><div class="ct-row"><span class="name">{esc(title)}{badge}</span>'
            f'<span class="val{" over" if over else ""}">{value:,.0f} / {goal:,.0f} {esc(unit)}</span></div>'
            f'<div class="ct-bar"><div class="ct-fill {fill}" style="width:{share:.1f}%"></div></div></div>')


def nutrition_card(title: str, kcal: float, n: dict) -> str:
    tiles = "".join(
        f'<div class="ct-tile"><div class="k">{k}</div><div class="v">{v:.1f}g</div></div>'
        for k, v in (("PROTEIN", n["protein_g"]), ("SUGAR", n["sugar_g"]),
                     ("FAT", n["fat_g"]), ("CARBS", n["carbs_g"])))
    return (f'<div class="ct-card dark"><div class="ct-row"><span class="ct-label">{esc(title)}</span>'
            f'<span class="ct-big" style="font-size:1.6rem">{kcal:,.0f} <small style="color:#BDB8AF">kcal</small>'
            f'</span></div><div class="ct-tiles">{tiles}</div></div>')
