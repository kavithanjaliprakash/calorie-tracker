"""Add food: type it (or 1-tap a recent food) -> confirm the match and amount -> add to the log.

Two steps on one page: search, then confirm (session_state['af_pick'] holds the chosen food).
Photo logging arrives in Phase 4.
"""
import datetime as dt

import streamlit as st

from services import db, theme
from services.liquids import unit_label
from services.theme import esc
from services.ui import (IST, SOURCE_LABELS, amount_text, current_user, fmt_qty, food_emoji, food_label,
                         order_units, parse_query, quick_amounts, search, short_unit, today_ist,
                         unit_options)

user = current_user()
day: dt.date = st.session_state.get("day", today_ist())
logging_past_day = day != today_ist()
SUGGESTIONS = {"2 idlis": "🍚", "Chai": "☕", "Parle-G": "🍪", "Dal": "🍛", "Lay's Magic Masala": "🍟"}


def food_title(food: dict) -> str:
    brand = (food.get("brand") or "").strip()
    name = food["name"].strip()
    return name if not brand or brand.lower() in name.lower() else f"{brand} {name}"


def eaten_at() -> dt.datetime | None:
    """Now for today; lunchtime on the day being viewed if it's an earlier day."""
    return dt.datetime.combine(day, dt.time(13, 0), tzinfo=IST) if logging_past_day else None


def add(food: dict, quantity: float, unit: str, grams: float, kcal: float) -> None:
    try:
        db.add_log(user, food, quantity, unit, eaten_at())
    except Exception as exc:
        st.error(f"Couldn't add that. Check your connection and try again.\n\n({exc})")
        st.stop()
    for key in ("af_pick", "af_matches", "af_query", "af_hint", "af_chip", "undo"):
        st.session_state.pop(key, None)
    liquid = bool(food.get("is_liquid"))
    st.session_state["flash"] = f"Added {amount_text(quantity, unit, grams, liquid)} · {kcal:,.0f} kcal"
    st.switch_page("views/today.py")


def use_suggestion() -> None:
    if st.session_state.get("af_chip"):
        st.session_state["af_query"] = st.session_state["af_chip"]


def header(title: str, back_key: str | None = None) -> bool:
    """Back button + title. Returns True when back was tapped (search step goes to Today instead)."""
    c1, c2 = st.columns([1, 6], vertical_alignment="center")
    with c1.container(key="daynav_back"):
        tapped = st.button("", icon=":material/arrow_back:", key=back_key or "af_home", help="Back")
    c2.markdown(f'<div class="ct-title">{esc(title)}</div>', unsafe_allow_html=True)
    return tapped


# ======================================================================= step 2: confirm
def confirm(food: dict, matches: list[dict]) -> None:
    liquid = bool(food.get("is_liquid"))
    if header("How much did you have?", "af_back"):
        st.session_state.pop("af_pick", None)
        st.rerun()

    emoji, tint = food_emoji(food)
    best = bool(matches) and matches[0]["food_id"] == food["food_id"]
    brand = (food.get("brand") or "").strip()
    per = "100 ml" if liquid else "100 g"
    facts = [f"{float(food['kcal_100g']):.0f} kcal per {per}"]
    if food.get("net_weight_g"):
        facts.append(f"{float(food['net_weight_g']):g} {'ml' if liquid else 'g'} pack")
    badge = (f'<span class="ct-pill" style="background:{theme.TINT[theme.PROTEIN]};color:{theme.PROTEIN}">'
             'Best match</span>' if best else "")
    st.markdown(
        f'<div class="ct-card"><div class="ct-food"><div class="big" style="background:{tint}">{emoji}</div>'
        '<div style="min-width:0">' + (f'<div class="ct-small">{esc(brand)}</div>' if brand else "")
        + f'<div class="t">{esc(food["name"])}</div><div class="ct-small">{esc(" · ".join(facts))}</div>'
        f'<div style="margin-top:6px">{badge} <span class="ct-small">From the '
        f'{esc(SOURCE_LABELS.get(food["source"], food["source"]))}</span></div></div></div></div>',
        unsafe_allow_html=True)
    others = [m for m in matches if m["food_id"] != food["food_id"]][:3]
    if others:
        with st.popover("Not this? See other matches", icon=":material/swap_horiz:", width="stretch"):
            for m in others:
                e, _ = food_emoji(m)
                if st.button(f"{e}  {food_label(m)}", key=f"alt_{m['food_id']}", width="stretch"):
                    st.session_state["af_pick"] = m["food_id"]
                    st.rerun()

    # ---- amount
    options = unit_options(food)
    units = order_units(options, liquid)
    default = db.default_unit(options)
    main = units[:3] + ([units[-1]] if units[-1] in ("g", "ml") and units[-1] not in units[:3] else [])
    extra = [u for u in units if u not in main]
    with st.container(key="card_howmuch"):
        choice = st.segmented_control(
            "Measure in", main + (["More…"] if extra else []),
            default=default if default in main else ("More…" if extra else main[0]),
            format_func=lambda u: u if u == "More…" else short_unit(u, liquid), key=f"seg_{food['food_id']}")
        if choice == "More…":
            unit = st.selectbox("Other units", extra, format_func=lambda u: unit_label(u, options[u], liquid),
                                index=extra.index(default) if default in extra else 0,
                                key=f"more_{food['food_id']}")
        else:
            unit = choice or default
        measure = unit in ("g", "ml")
        hint = st.session_state.get("af_hint")
        qty_key = f"q_{food['food_id']}_{unit}"
        if qty_key not in st.session_state:
            st.session_state[qty_key] = 100.0 if unit == "g" else 200.0 if unit == "ml" else float(hint or 1)

        def set_quick(pkey: str = f"qp_{food['food_id']}_{unit}", target: str = qty_key) -> None:
            if st.session_state.get(pkey) is not None:
                st.session_state[target] = float(st.session_state[pkey])

        quantity = st.number_input(
            "How many grams?" if unit == "g" else "How many ml?" if unit == "ml" else f"How many ({unit})?",
            min_value=1.0 if measure else 0.25, step=10.0 if measure else 0.5, format="%g", key=qty_key)
        st.pills("Quick amounts", quick_amounts(unit), format_func=fmt_qty, key=f"qp_{food['food_id']}_{unit}",
                 on_change=set_quick, label_visibility="collapsed")

    grams = db.grams_for(quantity, unit, options)
    n = db.nutrition_for(food, grams)
    st.markdown(
        '<div class="ct-card"><div style="display:flex;justify-content:space-between;align-items:flex-end">'
        f'<div><div class="ct-small">You had {esc(amount_text(quantity, unit, grams, liquid))}</div>'
        f'<div class="ct-kcalbig">{n["kcal"]:,.0f}<span style="font-size:1rem;color:{theme.MUTED}"> kcal</span>'
        '</div></div></div>' + theme.nutrition_tiles(n) + '</div>', unsafe_allow_html=True)
    notes = []
    if food["source"] == "indb":
        notes.append("For dishes, the databank counts only added sugar, not natural sugar.")
    if not food.get("verified"):
        notes.append("This label's calories don't match its protein, carbs and fat, so the numbers may be off.")
    if logging_past_day:
        notes.append(f"This goes into your log for {day:%A}, {day.day} {day:%b}.")
    for note in notes:
        st.caption(note)
    label = "Add to today's log" if not logging_past_day else f"Add to {day.day} {day:%b}"
    if st.button(label, icon=":material/check:", type="primary", width="stretch", key="af_save"):
        add(food, quantity, unit, grams, n["kcal"])


# ======================================================================= step 1: search
def search_step() -> None:
    if header("Add food"):
        st.switch_page("views/today.py")

    with st.container(key="card_typebox"):
        st.text_input("What did you eat?", placeholder="Search, e.g. 2 idlis or Lay's Magic Masala",
                      key="af_query", icon=":material/search:")
        st.pills("Try", list(SUGGESTIONS), format_func=lambda s: f"{SUGGESTIONS[s]} {s}", key="af_chip",
                 on_change=use_suggestion, label_visibility="collapsed")
        st.caption("Logging from a photo is coming soon.")

    hint, text = parse_query(st.session_state.get("af_query", ""))
    if text:
        try:
            matches = search(text)
        except Exception as exc:
            st.error(f"Search couldn't reach the food databases. Try again in a moment.\n\n({exc})")
            return
        if not matches:
            st.warning("No match found. Try the brand name, another spelling or a simpler dish name, "
                       "like “dal” instead of “mom's dal”.")
            return
        st.markdown(theme.section("Pick the closest match", f"{len(matches)} found"), unsafe_allow_html=True)
        for m in matches:
            e, _ = food_emoji(m)
            if st.button(f"{e}  {food_label(m)}", key=f"pick_{m['food_id']}", width="stretch"):
                st.session_state.update(af_pick=m["food_id"], af_matches=matches, af_hint=hint)
                st.rerun()
        return

    # Nothing typed yet: 1-tap recent foods
    try:
        recent = db.recent_foods(user, limit=5)
    except Exception:
        recent = []
    st.markdown(theme.section("Your usual", "Tap + to add the same amount again" if recent else "", theme.KCAL),
                unsafe_allow_html=True)
    if not recent:
        st.caption("Foods you add often show up here, so you can add them again with one tap.")
    for r in recent:
        liquid = bool(r.get("is_liquid"))
        options = unit_options(r)
        unit, _ = db.resolve_unit(r["unit_name"], options)
        qty = float(r["quantity"]) if unit == r["unit_name"] else 1.0
        grams = db.grams_for(qty, unit, options)
        kcal = db.nutrition_for(r, grams)["kcal"]
        e, tint = food_emoji(r)
        with st.container(key=f"entry_recent_{r['food_id']}"):
            c1, c2 = st.columns([8, 2], vertical_alignment="center")
            c1.markdown(theme.food_row(e, tint, food_title(r), amount_text(qty, unit, grams, liquid), kcal),
                        unsafe_allow_html=True)
            if c2.button("", icon=":material/add:", key=f"recent_{r['food_id']}", help="Add again",
                         width="stretch"):
                add(r, qty, unit, grams, kcal)


pick = st.session_state.get("af_pick")
matches = st.session_state.get("af_matches") or []
chosen = next((m for m in matches if m["food_id"] == pick), None)
if chosen:
    confirm(chosen, matches)
else:
    st.session_state.pop("af_pick", None)
    search_step()
