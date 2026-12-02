"""Look and feel: a phone-app layout with a spice palette, one colour per nutrient.

Calories saffron · protein curry-leaf green · sugar rose · fat ghee yellow · carbs jamun purple.
inject() adds the CSS; the html helpers build read-only pieces (rings, tiles, rows).
Anything a user can type goes through esc() before it lands in HTML.
"""
from __future__ import annotations

import html
import math

import streamlit as st

INK = "#241F3A"
BG = "#F5F4FA"
LINE = "#E6E3F0"
MUTED = "#6E6987"
KCAL = "#F06418"
PROTEIN = "#169B62"
SUGAR = "#E23D7A"
FAT = "#E9A800"
CARBS = "#6A4BD8"
OVER = "#E5484D"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Figtree:wght@400;500;600;700&display=swap');
:root {{ --ink:{INK}; --bg:{BG}; --line:{LINE}; --muted:{MUTED}; --kcal:{KCAL}; --protein:{PROTEIN};
         --sugar:{SUGAR}; --fat:{FAT}; --carbs:{CARBS}; --over:{OVER}; }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp button, .stApp textarea {{
    font-family:'Figtree', system-ui, sans-serif; }}
.stApp {{ background:var(--bg); color:var(--ink); }}
.block-container {{ max-width:460px; padding:1rem 1rem 10rem; }}
header[data-testid="stHeader"] {{ background:transparent; height:0; }}
[data-testid="stToolbar"], [data-testid="stDecoration"] {{ display:none; }}
.ct-display, .stApp h1, .stApp h2, .stApp h3 {{ font-family:'Bricolage Grotesque', 'Figtree', sans-serif; }}

/* phones: keep rows side by side instead of stacking */
[data-testid="stHorizontalBlock"] {{ flex-wrap:nowrap !important; gap:.5rem !important; }}
[data-testid="stColumn"] {{ min-width:0 !important; }}

/* type */
.ct-hello {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:1.75rem;
             letter-spacing:-0.02em; line-height:1.1; margin:0; }}
.ct-title {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:1.4rem; letter-spacing:-0.01em; }}
.ct-hero {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:2rem; line-height:1.05;
            letter-spacing:-0.02em; margin:.6rem 0 .5rem; }}
.ct-sub {{ color:var(--muted); font-size:.95rem; line-height:1.5; }}
.ct-small {{ color:var(--muted); font-size:.82rem; }}
.ct-section {{ display:flex; justify-content:space-between; align-items:baseline; margin:18px 2px 6px; }}
.ct-section b {{ font-size:1rem; }}
.ct-section span {{ color:var(--muted); font-size:.85rem; }}
.ct-dot {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; vertical-align:1px; }}
.ct-pill {{ display:inline-block; font-size:.75rem; font-weight:700; border-radius:99px; padding:3px 10px; }}

/* cards: white on lavender-grey, thin line, no heavy shadow */
.ct-card {{ background:#fff; border:1px solid var(--line); border-radius:24px; padding:16px 18px; margin:6px 0 10px; }}
[class*="st-key-card_"] {{ background:#fff; border:1px solid var(--line) !important;
    border-radius:20px !important; padding:14px 16px; }}

/* calorie ring + macro rings */
.ct-today {{ display:flex; align-items:center; gap:16px; }}
.ct-ring {{ position:relative; flex:none; }}
.ct-ring svg {{ display:block; transform:rotate(-90deg); }}
.ct-ring .arc {{ animation:ct-draw .9s cubic-bezier(.2,.8,.2,1) both; }}
@keyframes ct-draw {{ from {{ stroke-dashoffset:var(--full); }} }}
@media (prefers-reduced-motion: reduce) {{ .ct-ring .arc {{ animation:none; }} }}
.ct-ring .mid {{ position:absolute; inset:0; display:flex; flex-direction:column; align-items:center;
                 justify-content:center; text-align:center; line-height:1.05; }}
.ct-ring .mid b {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800; letter-spacing:-0.02em; }}
.ct-ring .mid span {{ color:var(--muted); font-size:.72rem; }}
.ct-stat {{ margin:4px 0 10px; }}
.ct-stat b {{ font-family:'Bricolage Grotesque', sans-serif; font-size:1.45rem; font-weight:800; display:block; line-height:1; }}
.ct-stat span {{ color:var(--muted); font-size:.8rem; }}
.ct-macros {{ display:grid; grid-template-columns:repeat(3,1fr); gap:6px; margin-top:12px;
              border-top:1px solid var(--line); padding-top:14px; }}
.ct-macro {{ display:flex; flex-direction:column; align-items:center; text-align:center; }}
.ct-macro .name {{ font-weight:700; font-size:.85rem; margin-top:6px; }}
.ct-macro .val {{ color:var(--muted); font-size:.75rem; }}
.ct-macro .flag {{ font-size:.68rem; font-weight:700; border-radius:99px; padding:1px 8px; margin-top:3px; }}

/* food rows (Today entries, recent foods) */
[class*="st-key-entry_"] [data-testid="stMarkdownContainer"] {{ margin-bottom:0 !important; }}
/* whole Today entry is one big tap target: the Edit button is stretched invisibly over the row */
[class*="st-key-entry_"] {{ position:relative; cursor:pointer; transition:transform .08s ease, border-color .15s; }}
[class*="st-key-entry_"]:active {{ transform:scale(.985); }}
[class*="st-key-entry_"]:hover, [class*="st-key-entry_"]:focus-within {{ border-color:#FFC59E; }}
[class*="st-key-open_"] {{ position:absolute !important; inset:0; z-index:2; margin:0 !important;
    width:100% !important; height:100% !important; max-width:none !important; }}
[class*="st-key-open_"] .stButton, [class*="st-key-open_"] button {{ width:100% !important; height:100% !important; }}
[class*="st-key-open_"] button {{ opacity:0; border:none; }}
.ct-chev {{ color:#B9B4CC; font-size:1.4rem; line-height:1; margin-left:2px; }}
[class*="st-key-entry_"] [data-testid="stElementContainer"], [class*="st-key-entry_"] [data-testid="stColumn"] {{
    overflow:visible; }}
.ct-row {{ padding:2px 0; }}
[class*="st-key-entry_"] {{ background:#fff; border:1px solid var(--line); border-radius:18px; padding:8px 8px 8px 10px; }}
.ct-row {{ display:flex; align-items:center; gap:10px; min-width:0; }}
.ct-emoji {{ flex:none; width:42px; height:42px; border-radius:14px; display:flex; align-items:center;
             justify-content:center; font-size:1.35rem; }}
.ct-row .txt {{ min-width:0; }}
.ct-row .n {{ font-weight:700; font-size:.95rem; line-height:1.2; overflow:hidden; text-overflow:ellipsis;
              display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; }}
.ct-row .d {{ color:var(--muted); font-size:.8rem; margin-top:2px; }}
.ct-kcal {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:1.02rem; white-space:nowrap; }}
.ct-kcal small {{ font-family:'Figtree', sans-serif; font-weight:600; color:var(--muted); font-size:.72rem; }}

/* confirm: food header + nutrition tiles */
.ct-food {{ display:flex; gap:14px; align-items:center; }}
.ct-food .big {{ width:64px; height:64px; border-radius:20px; font-size:2rem; display:flex; align-items:center;
                 justify-content:center; flex:none; }}
.ct-food .t {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:1.25rem; line-height:1.15; }}
.ct-tiles {{ display:grid; grid-template-columns:repeat(4,1fr); gap:8px; margin-top:12px; }}
.ct-tile {{ border-radius:16px; padding:10px 4px; text-align:center; }}
.ct-tile b {{ display:block; font-family:'Bricolage Grotesque', sans-serif; font-size:1.05rem; font-weight:800; }}
.ct-tile span {{ font-size:.72rem; font-weight:600; }}
.ct-kcalbig {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800; font-size:2.6rem; line-height:1;
               color:var(--kcal); letter-spacing:-0.03em; }}

/* buttons: tap feedback like a phone */
.stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] > div > button {{
    border-radius:14px; border:1px solid var(--line); font-weight:600; transition:transform .08s ease; }}
.stButton > button:active, .stFormSubmitButton > button:active {{ transform:scale(.97); }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"] {{
    background:var(--kcal); border-color:var(--kcal); color:#fff; padding:.8rem 1rem; font-size:1.02rem;
    border-radius:16px; }}
.stButton > button:focus-visible {{ outline:3px solid #FFC59E; outline-offset:2px; }}
[class*="st-key-pick_"] button, [class*="st-key-alt_"] button {{ justify-content:flex-start; text-align:left;
    background:#fff; padding:.7rem .9rem; border-radius:16px; }}
[class*="st-key-pick_"] button > div, [class*="st-key-alt_"] button > div {{ justify-content:flex-start; width:100%; }}
[class*="st-key-pick_"] button p, [class*="st-key-alt_"] button p {{ text-align:left; }}
[class*="st-key-recent_"] button {{ color:var(--kcal); border-color:#FFD2B5; background:#FFF4EC; }}
[class*="st-key-edit_"] button {{
    border:none !important; background:transparent !important; color:var(--muted); padding:4px; min-height:0; }}
.st-key-avatar button {{ width:42px; height:42px; border-radius:50% !important; background:var(--carbs) !important;
    color:#fff !important; border:none !important; font-weight:800; padding:0; }}
[class*="st-key-edit_"] button div[aria-hidden="true"], .st-key-avatar button div[aria-hidden="true"] {{ display:none; }}
[class*="st-key-daynav_"] button {{ border-radius:50% !important; width:34px; height:34px; padding:0; min-height:0;
    background:#fff; }}

/* edit sheet (st.dialog) */
[role="dialog"] {{ border-radius:24px !important; }}
[role="dialog"] .stButton > button:not([kind="primary"]) {{ color:var(--over); border-color:#F6C9CB; }}

/* inputs */
[data-baseweb="input"], [data-baseweb="select"] > div {{ border-radius:14px !important; }}
[data-testid="stNumberInput"] input {{ font-family:'Bricolage Grotesque', sans-serif; font-weight:800;
    font-size:1.25rem; text-align:center; }}
[data-testid="stTextInput"] input {{ font-size:1rem; }}

/* floating Add food button + tab bar */
.st-key-fab {{ position:fixed; right:max(16px, calc(50% - 214px)); bottom:84px; z-index:1001; width:auto; }}
.st-key-fab button {{ border-radius:99px !important; padding:.85rem 1.3rem !important;
    box-shadow:0 8px 20px rgba(240,100,24,.35); }}
.st-key-bottomnav {{ position:fixed; left:50%; transform:translateX(-50%); bottom:0; width:min(460px, 100%);
    background:rgba(255,255,255,.96); backdrop-filter:blur(8px); border-top:1px solid var(--line);
    z-index:1000; padding:6px 18px calc(8px + env(safe-area-inset-bottom)); }}
.st-key-bottomnav [data-testid="stPageLink"] a {{ justify-content:center; border-radius:14px; padding:7px 0; }}
.st-key-bottomnav [data-testid="stPageLink"] p {{ font-weight:600; font-size:.85rem; }}
.st-key-nav_active [data-testid="stPageLink"] a {{ background:#FFF1E7; }}
.st-key-nav_active [data-testid="stPageLink"] a * {{ color:var(--kcal) !important; }}
</style>
"""

# soft tints for emoji tiles and nutrition tiles
TINT = {KCAL: "#FFF1E7", PROTEIN: "#E6F6EE", SUGAR: "#FDE8F0", FAT: "#FFF6D6", CARBS: "#EEEAFD", OVER: "#FDECEC"}


def inject() -> None:
    st.html(CSS)


def esc(text) -> str:
    return html.escape(str(text if text is not None else ""))


def section(title: str, right: str = "", color: str | None = None) -> str:
    dot = f'<span class="ct-dot" style="background:{color}"></span>' if color else ""
    return f'<div class="ct-section"><b>{dot}{esc(title)}</b><span>{esc(right)}</span></div>'


def ring(value: float, goal: float, color: str, size: int, stroke: int, middle: str) -> str:
    """Circular progress. Past the goal the arc is full and turns red."""
    goal = float(goal) or 1.0
    share = min(value / goal, 1.0)
    over = value > goal
    r = (size - stroke) / 2
    full = 2 * math.pi * r
    arc_color = OVER if over else color
    return (
        f'<div class="ct-ring" style="width:{size}px;height:{size}px">'
        f'<svg width="{size}" height="{size}"><circle cx="{size/2}" cy="{size/2}" r="{r}" fill="none" '
        f'stroke="{TINT.get(color, "#EEE")}" stroke-width="{stroke}"/>'
        f'<circle class="arc" cx="{size/2}" cy="{size/2}" r="{r}" fill="none" stroke="{arc_color}" '
        f'stroke-width="{stroke}" stroke-linecap="round" stroke-dasharray="{full:.1f}" '
        f'stroke-dashoffset="{full * (1 - share):.1f}" style="--full:{full:.1f}"/></svg>'
        f'<div class="mid">{middle}</div></div>')


def macro(name: str, value: float, goal: float, color: str, kind: str) -> str:
    """Small ring for protein (target: aim to reach) or sugar/fat (limit: stay under)."""
    goal = float(goal)
    middle = f'<b style="font-size:1rem">{value:,.0f}</b><span>g</span>'
    if kind == "limit" and value > goal:
        flag = f'<span class="flag" style="background:{TINT[OVER]};color:{OVER}">Over limit by {value - goal:,.0f} g</span>'
    elif kind == "target" and value >= goal:
        flag = f'<span class="flag" style="background:{TINT[PROTEIN]};color:{PROTEIN}">Target reached</span>'
    else:
        left = goal - value
        flag = f'<span class="val">{left:,.0f} g {"to go" if kind == "target" else "left"}</span>'
    return (f'<div class="ct-macro">{ring(value, goal, color, 70, 8, middle)}'
            f'<div class="name">{esc(name)}</div><div class="val">of {goal:,.0f} g</div>{flag}</div>')


def food_row(emoji: str, tint: str, name: str, detail: str, kcal: float | None = None,
             chevron: bool = False) -> str:
    kcal_html = (f'<div class="ct-kcal" style="margin-left:auto">{kcal:,.0f} <small>kcal</small></div>'
                 if kcal is not None else "")
    arrow = '<span class="ct-chev" aria-hidden="true">›</span>' if chevron else ""
    return (f'<div class="ct-row"><div class="ct-emoji" style="background:{tint}">{emoji}</div>'
            f'<div class="txt"><div class="n">{esc(name)}</div><div class="d">{esc(detail)}</div></div>'
            f'{kcal_html}{arrow}</div>')


def nutrition_tiles(n: dict) -> str:
    tiles = "".join(
        f'<div class="ct-tile" style="background:{TINT[c]}"><b style="color:{c}">{v:.1f}g</b>'
        f'<span>{k}</span></div>'
        for k, v, c in (("Protein", n["protein_g"], PROTEIN), ("Carbs", n["carbs_g"], CARBS),
                        ("Sugar", n["sugar_g"], SUGAR), ("Fat", n["fat_g"], FAT)))
    return f'<div class="ct-tiles">{tiles}</div>'
