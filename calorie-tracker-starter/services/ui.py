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
    """Top matches; when one is a strong match, weak look-alikes (e.g. 'Goosberry' for 'idlis') are dropped."""
    foods = find_foods(query, limit=5)
    if foods and float(foods[0].get("score") or 0) >= 0.6:
        foods = [f for f in foods if float(f.get("score") or 0) >= 0.45]
    return foods


@st.cache_data(ttl=3600, show_spinner=False)
def unit_options(food: dict) -> dict[str, float]:
    return db.get_unit_options(food)


# ---------------------------------------------------------------- add-food helpers
_NUMBER_WORDS = {"half": 0.5, "½": 0.5, "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4}
# Common household units shown first when a food has no units of its own.
_PREFERRED = ("katori", "plate", "piece", "glass", "cup", "tea cup", "bowl", "slice", "handful",
              "ladle", "scoop", "tablespoon", "teaspoon", "litre")


def parse_query(text: str) -> tuple[float | None, str]:
    """'2 idlis' -> (2, 'idlis'); 'half plate biryani' -> (0.5, 'plate biryani'); 'dal' -> (None, 'dal')."""
    words = " ".join((text or "").split()).split(" ")
    if len(words) > 1:
        first = words[0].lower()
        try:
            return float(first), " ".join(words[1:])
        except ValueError:
            if first in _NUMBER_WORDS:
                return float(_NUMBER_WORDS[first]), " ".join(words[1:])
    return None, " ".join(words)


def order_units(options: dict[str, float], is_liquid: bool) -> list[str]:
    """Units in the order the picker shows them: pack/serving, the food's own units, household units,
    then grams or ml last."""
    measure = "ml" if is_liquid else "g"
    head = [u for u in ("pack", "serving") if u in options]
    if is_liquid:  # unit_options already lists the drink's own units before glass / cup / litre
        return head + [u for u in options if u not in head and u != "ml"] + (["ml"] if "ml" in options else [])
    own = [u for u in options if u not in head and u not in _PREFERRED and u not in ("g", "ml")]
    common = [u for u in _PREFERRED if u in options and u not in head]
    tail = [measure] if measure in options else []
    return head + own + common + tail


def short_unit(unit: str, is_liquid: bool) -> str:
    return {"g": "Grams", "ml": "ml"}.get(unit, unit.capitalize())


def quick_amounts(unit: str) -> list[float]:
    if unit == "g":
        return [50, 100, 150, 200]
    if unit == "ml":
        return [100, 200, 250, 500]
    return [0.5, 1, 2, 3]


def fmt_qty(q: float) -> str:
    return {0.25: "¼", 0.5: "½", 0.75: "¾"}.get(float(q), f"{q:g}")


@st.cache_data(ttl=3600, show_spinner=False)
def food_by_id(food_id: int) -> dict | None:
    return db.get_food(food_id)


# ---------------------------------------------------------------- food emoji + meals
_EMOJI = (  # first keyword found in the name wins
    (("chai", "tea", "coffee", "kehwa", "kahwa", "espresso"), "☕"),
    (("lassi", "milk", "shake", "smoothie", "buttermilk", "chaas", "doodh"), "🥛"),
    (("juice", "sharbat", "cooler", "lemonade", "panna", "cola", "soda", "drink"), "🧃"),
    (("soup", "rasam", "stock", "canjee"), "🍲"),
    (("biscuit", "cookie", "parle", "marie", "rusk", "bourbon", "oreo"), "🍪"),
    (("chips", "lay's", "lays", "kurkure", "wafer", "fries"), "🍟"),
    (("bhujia", "namkeen", "mixture", "sev", "chivda", "chakli", "murukku"), "🥨"),
    (("biryani", "pulao", "rice", "khichdi", "pongal", "idli"), "🍚"),
    (("roti", "chapati", "paratha", "parantha", "naan", "phulka", "puri", "poori", "kulcha"), "🫓"),
    (("dosa", "uttapam", "appam", "chilla", "pancake"), "🥞"),
    (("samosa", "kachori", "momo", "dumpling"), "🥟"),
    (("dal", "sambar", "curry", "sabzi", "korma", "masala", "rajma", "chole", "kadhi"), "🍛"),
    (("egg", "omelette"), "🥚"),
    (("chicken", "mutton", "meat", "keema", "kebab"), "🍗"),
    (("fish", "prawn", "shrimp", "crab"), "🐟"),
    (("paneer", "cheese", "tofu"), "🧀"),
    (("chocolate", "dairy milk", "kitkat"), "🍫"),
    (("ladoo", "laddoo", "barfi", "burfi", "halwa", "jalebi", "gulab", "rasgulla", "peda", "kheer", "sweet"), "🍬"),
    (("cake", "pastry", "muffin"), "🍰"),
    (("ice cream", "kulfi"), "🍨"),
    (("noodle", "maggi", "pasta"), "🍜"),
    (("bread", "pav", "toast", "bun"), "🍞"),
    (("poha", "upma", "oats", "muesli", "cornflakes"), "🥣"),
    (("banana",), "🍌"), (("mango",), "🥭"), (("apple",), "🍎"), (("orange",), "🍊"),
    (("nut", "almond", "cashew", "peanut"), "🥜"),
    (("salad", "spinach", "palak", "cabbage", "vegetable"), "🥗"),
)


def food_emoji(food: dict) -> tuple[str, str]:
    """(emoji, tile tint) for a food, from its name; falls back on drink / pack / dish / raw."""
    from services import theme  # local import: theme imports nothing from here

    name = f"{food.get('brand') or ''} {food.get('name') or ''}".lower()
    emoji = next((e for words, e in _EMOJI if any(w in name for w in words)), None)
    if emoji is None:
        emoji = ("🥤" if food.get("is_liquid") else
                 {"packaged": "🛍️", "dish": "🍛", "raw": "🥕"}.get(food.get("food_type"), "🍽️"))
    tint = (theme.TINT[theme.CARBS] if food.get("is_liquid") else
            {"packaged": theme.TINT[theme.FAT], "dish": theme.TINT[theme.KCAL],
             "raw": theme.TINT[theme.PROTEIN]}.get(food.get("food_type"), theme.TINT[theme.KCAL]))
    return emoji, tint


MEALS = (("Breakfast", 4, 11), ("Lunch", 11, 16), ("Snacks", 16, 19), ("Dinner", 19, 28))


def meal_of(when: dt.datetime) -> str:
    """Meal from the time it was logged (India time). After midnight counts as dinner."""
    hour = when.astimezone(IST).hour
    hour = hour + 24 if hour < 4 else hour
    return next(name for name, start, end in MEALS if start <= hour < end)
