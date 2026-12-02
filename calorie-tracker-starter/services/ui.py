"""Small helpers shared by the screens: who the user is, today's date in India, cached lookups."""
from __future__ import annotations

import datetime as dt

import streamlit as st

from services import db
from services.lookup import find_foods

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))  # India has no daylight saving

SOURCE_LABELS = {
    "off": "Open Food Facts",
    "indb": "Indian Nutrient Databank",
    "user_label": "Added from a label photo",
}


def clean_name(name: str | None) -> str:
    """The key logs are saved under: trimmed and lower-case, so 'Kavitha ' and 'kavitha' match."""
    return " ".join((name or "").split()).lower()


def current_user() -> str:
    return st.session_state["user"]


def today_ist() -> dt.date:
    return dt.datetime.now(IST).date()


def food_label(food: dict) -> str:
    brand = (food.get("brand") or "").strip()
    name = food["name"].strip()
    title = name if not brand or brand.lower() in name.lower() else f"{brand} {name}"
    per = "100 ml" if food.get("is_liquid") else "100 g"
    return f"{title} · {float(food['kcal_100g']):.0f} kcal/{per}"


def amount_text(quantity: float, unit: str, grams: float, is_liquid: bool) -> str:
    """'2 idli · 50.2 g', '1 glass · 250 ml', '300 ml', '100 g'."""
    measure = "ml" if is_liquid else "g"
    if unit in ("g", "ml"):
        return f"{grams:g} {measure}"
    return f"{quantity:g} {unit} · {grams:g} {measure}"


@st.cache_data(ttl=600, show_spinner="Looking it up…")
def search(query: str) -> list[dict]:
    return find_foods(query, limit=5)


@st.cache_data(ttl=3600, show_spinner=False)
def unit_options(food: dict) -> dict[str, float]:
    return db.get_unit_options(food)
