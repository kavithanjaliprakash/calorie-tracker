"""Add food: type it (or 1-tap a recent food) -> confirm the match and amount -> save.

Two steps on one page: search, then confirm (session_state['af_pick'] holds the chosen food).
Photo logging arrives in Phase 4.
"""
import datetime as dt

import streamlit as st

from services import db, theme
from services.liquids import unit_label
from services.theme import esc
from services.ui import (IST, SOURCE_LABELS, amount_text, current_user, fmt_qty, food_label,
                         order_units, parse_query, quick_amounts, search, short_unit, today_ist,
                         unit_options)

user = current_user()
day: dt.date = st.session_state.get("day", today_ist())
logging_past_day = day != today_ist()
SUGGESTIONS = ["2 idlis", "Parle-G", "Masala chai", "Dal", "Lay's Magic Masala"]


def food_title(food: dict) -> str:
    brand = (food.get("brand") or "").strip()
    name = food["name"].strip()
    return name if not brand or brand.lower() in name.lower() else f"{brand} {name}"


def eaten_at() -> dt.datetime | None:
    """Now for today; lunchtime on the day being viewed if it's an earlier day."""
    return dt.datetime.combine(day, dt.time(13, 0), tzinfo=IST) if logging_past_day else None


def save(food: dict, quantity: float, unit: str, grams: float, kcal: float) -> None:
    try:
        db.add_log(user, food, quantity, unit, eaten_at())
    except Exception as exc:
        st.error(f"Couldn't save that. Please try again.\n\n({exc})")
        st.stop()
    for key in ("af_pick", "af_matches", "af_query", "af_hint", "af_chip", "undo"):
        st.session_state.pop(key, None)
    liquid = bool(food.get("is_liquid"))
    st.session_state["flash"] = f"Logged {amount_text(quantity, unit, grams, liquid)} · {kcal:,.0f} kcal"
    st.switch_page("views/today.py")


def use_suggestion() -> None:
    if st.session_state.get("af_chip"):
        st.session_state["af_query"] = st.session_state["af_chip"]


# ======================================================================= step 2: confirm
def confirm(food: dict, matches: list[dict]) -> None:
    liquid = bool(food.get("is_liquid"))
    h1, h2 = st.columns([1, 5], vertical_alignment="center")
    if h1.button("←", key="af_back", help="Back to search"):
        st.session_state.pop("af_pick", None)
        st.rerun()
    best = matches and matches[0]["food_id"] == food["food_id"]
    h2.markdown(f'<div class="ct-row"><span class="ct-hello" style="font-size:1.35rem">Confirm food</span>'
                f'{"<span class=ct-tag>Best match</span>" if best else ""}</div>', unsafe_allow_html=True)

    icon = "🥤" if liquid else {"packaged": "📦", "dish": "🍛", "raw": "🥕"}.get(food["food_type"], "🍽️")
    size = []
    if food.get("net_weight_g"):
        size.append(f"{float(food['net_weight_g']):g} {'ml' if liquid else 'g'} pack")
    size.append(f"{float(food['kcal_100g']):.0f} kcal / 100 {'ml' if liquid else 'g'}")
    brand = (food.get("brand") or "").strip()
    st.markdown(
        '<div class="ct-card"><div class="ct-food">'
        f'<div class="ct-thumb">{icon}</div><div>'
        + (f'<div class="ct-label">{esc(brand)}</div>' if brand else "")
        + f'<div class="title">{esc(food["name"])}</div><div class="meta">{esc(" · ".join(size))}</div>'
        f'</div></div><hr><span class="ct-label">{esc(SOURCE_LABELS.get(food["source"], food["source"]))}'
        '</span></div>', unsafe_allow_html=True)
    others = [m for m in matches if m["food_id"] != food["food_id"]][:3]
    if others:
        with st.popover(f"Not this? See {len(others)} other match{'es' if len(others) > 1 else ''}",
                        use_container_width=True):
            for m in others:
                if st.button(food_label(m), key=f"alt_{m['food_id']}", use_container_width=True):
                    st.session_state["af_pick"] = m["food_id"]
                    st.rerun()

    # ---- how much
    options = unit_options(food)
    units = order_units(options, liquid)
    default = db.default_unit(options)
    main = units[:3] + ([units[-1]] if units[-1] in ("g", "ml") and units[-1] not in units[:3] else [])
    extra = [u for u in units if u not in main]
    with st.container(border=True, key="card_howmuch"):
        seg_key = f"seg_{food['food_id']}"
        choice = st.segmented_control(
            "How much did you eat?", main + (["More…"] if extra else []),
            default=default if default in main else ("More…" if extra else main[0]),
            format_func=lambda u: u if u == "More…" else short_unit(u, liquid), key=seg_key)
        if choice == "More…":
            unit = st.selectbox("Other units", extra, format_func=lambda u: unit_label(u, options[u], liquid),
                                index=extra.index(default) if default in extra else 0,
                                key=f"more_{food['food_id']}")
        else:
            unit = choice or default
        measure = unit in ("g", "ml")
        hint = st.session_state.get("af_hint")
        start = 100.0 if unit == "g" else 200.0 if unit == "ml" else float(hint or 1)
        qty_key = f"q_{food['food_id']}_{unit}"
        if qty_key not in st.session_state:
            st.session_state[qty_key] = start

        def set_quick(pkey: str = f"qp_{food['food_id']}_{unit}", target: str = qty_key) -> None:
            if st.session_state.get(pkey) is not None:
                st.session_state[target] = float(st.session_state[pkey])

        quantity = st.number_input(f"Amount ({'grams' if unit == 'g' else 'ml' if unit == 'ml' else unit})",
                                   min_value=1.0 if measure else 0.25, step=10.0 if measure else 0.5,
                                   format="%g", key=qty_key)
        st.pills("Quick amounts", quick_amounts(unit), format_func=fmt_qty, key=f"qp_{food['food_id']}_{unit}",
                 on_change=set_quick, label_visibility="collapsed")
        grams = db.grams_for(quantity, unit, options)
        st.markdown(f'<span class="ct-label">= {esc(amount_text(quantity, unit, grams, liquid))}</span>',
                    unsafe_allow_html=True)

    n = db.nutrition_for(food, grams)
    title = f"Nutrition for {amount_text(quantity, unit, grams, liquid)}"
    st.markdown(theme.nutrition_card(title, n["kcal"], n), unsafe_allow_html=True)
    if food["source"] == "indb":
        st.caption("For dishes the databank lists only added sugar, so natural sugar isn't counted.")
    if not food.get("verified"):
        st.caption(":orange[This label's calories don't quite match its protein, carbs and fat, "
                   "so these numbers may be a little off.]")
    if logging_past_day:
        st.caption(f"This will be logged on **{day:%A, %d %b}**.")
    if st.button("Save to today's log ✓" if not logging_past_day else f"Save to {day:%d %b} ✓",
                 type="primary", use_container_width=True, key="af_save"):
        save(food, quantity, unit, grams, n["kcal"])


# ======================================================================= step 1: search
def search_step() -> None:
    h1, h2 = st.columns([1, 5], vertical_alignment="center")
    h1.page_link("views/today.py", label="←", help="Back to Today")
    h2.markdown('<div class="ct-hello" style="font-size:1.35rem">Add food</div>'
                '<span class="ct-label">Type it · photo logging coming soon</span>', unsafe_allow_html=True)

    with st.container(border=True, key="card_typebox"):
        st.markdown('<span class="ct-label">Type what you ate</span>', unsafe_allow_html=True)
        st.text_input("What did you eat?", placeholder='e.g. "Lay\'s Magic Masala" or "2 idlis"',
                      key="af_query", label_visibility="collapsed")
        st.pills("Suggestions", SUGGESTIONS, key="af_chip", on_change=use_suggestion,
                 label_visibility="collapsed")

    hint, text = parse_query(st.session_state.get("af_query", ""))
    if text:
        try:
            matches = search(text)
        except Exception as exc:
            st.error(f"Search isn't working right now. Please try again in a moment.\n\n({exc})")
            return
        if not matches:
            st.warning("No match found. Try the brand name, another spelling, or a simpler dish name "
                       "(e.g. 'dal' instead of 'mom's dal').")
            return
        st.markdown(theme.label("Pick the closest match", f"{len(matches)} found"), unsafe_allow_html=True)
        for m in matches:
            label = food_label(m)
            if st.button(label, key=f"pick_{m['food_id']}", use_container_width=True):
                st.session_state.update(af_pick=m["food_id"], af_matches=matches, af_hint=hint)
                st.rerun()
        return

    # Nothing typed yet: 1-tap recent foods
    try:
        recent = db.recent_foods(user, limit=5)
    except Exception:
        recent = []
    st.markdown(theme.label("Recent & frequent (1-tap)", "Logs the same amount as last time" if recent else ""),
                unsafe_allow_html=True)
    if not recent:
        st.caption("Foods you log often will show up here for one-tap logging.")
    for r in recent:
        liquid = bool(r.get("is_liquid"))
        options = unit_options(r)
        unit, _ = db.resolve_unit(r["unit_name"], options)
        qty = float(r["quantity"]) if unit == r["unit_name"] else 1.0
        grams = db.grams_for(qty, unit, options)
        kcal = db.nutrition_for(r, grams)["kcal"]
        with st.container(key=f"entry_recent_{r['food_id']}"):
            c1, c2 = st.columns([5, 2], vertical_alignment="center")
            c1.markdown(f'<div class="ct-entry"><div class="n">{esc(food_title(r))}</div>'
                        f'<div class="d">{esc(amount_text(qty, unit, grams, liquid))} · {kcal:,.0f} kcal</div>'
                        '</div>', unsafe_allow_html=True)
            if c2.button("＋ Log", key=f"recent_{r['food_id']}", use_container_width=True):
                save(r, qty, unit, grams, kcal)


pick = st.session_state.get("af_pick")
matches = st.session_state.get("af_matches") or []
chosen = next((m for m in matches if m["food_id"] == pick), None)
if chosen:
    confirm(chosen, matches)
else:
    st.session_state.pop("af_pick", None)
    search_step()
