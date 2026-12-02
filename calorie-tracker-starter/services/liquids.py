"""Which foods are drinks, and the units they're measured in.

Drinks are logged in ml. Nutrition stays per 100 g in the database (Open Food Facts gives
drinks per 100 ml), and we count 1 ml as 1 g: close for most drinks (milk is ~3% heavier).
"""
from __future__ import annotations

import re

# Grams (= ml) per unit for drinks. Order is the order shown in the unit picker.
LIQUID_UNITS: dict[str, float] = {
    "glass": 250,
    "cup": 200,
    "tea cup": 150,
    "bowl": 200,  # soups, rasam
    "litre": 1000,
    "tablespoon": 15,
    "teaspoon": 5,
    "ml": 1,
}

_DRINK_WORDS = (
    "tea", "chai", "kehwa", "kahwa", "coffee", "espresso", "espreso", "latte", "cappuccino",
    "milk", "doodh", "buttermilk", "butter milk", "chaas", "chhaas", "chhach", "lassi",
    "juice", "shake", "milkshake", "smoothie", "soup", "rasam", "stock", "broth",
    "sharbat", "sherbet", "cooler", "lemonade", "nimbu pani", "shikanji", "jaljeera",
    "panna", "coconut water", "kanji", "canjee", "thandai", "drink", "beverage", "water",
    "soda", "cola", "beer", "wine", "mocktail", "cocktail", "punch", "tonic", "kadha",
)
# Words that mean it's solid even if a drink word appears ("milk powder", "milk chocolate").
_SOLID_WORDS = (
    "powder", "khoa", "khoya", "paneer", "cheese", "channa", "chhena", "chocolate", "biscuit",
    "bikis", "cookie", "cake", "bread", "ice cream", "kulfi", "mousse", "custard", "pudding",
    "halwa", "barfi", "burfi", "peda", "rabri", "kheer", "payasam", "curd", "dahi", "yogurt",
    "toffee", "candy", "bar", "masala", "leaves", "bag", "premix", "condensed", "dried", "dry",
    "canned", "cubes", "sauce", "sorbet", "jelly", "drops", "alaska", "bicarbonate", "seed",
    "lily", "cress", "chestnut", "melon", "keerai", "kora", "fish", "machli", "mussel",
)
# "in water", "with milk" describe an ingredient, not a drink ("fish in coconut milk").
_INGREDIENT_PHRASE = re.compile(
    r"\b(?:in|with)\s+(?:unsalted\s+|whole\s+|coconut\s+)?(?:water|milk|juice|syrup)\b")
# Always drinks, even with a solid word in the name ("milkshake with ice cream", "cheese soup")...
_ALWAYS_DRINK = ("soup", "shake", "milkshake", "smoothie", "lassi", "cold coffee", "rasam")
# ...unless the name says it's a dry mix ("rasam powder", "soup cubes").
_DRY_MIX = ("powder", "masala", "cubes", "premix", "sorbet", "sandwich", "biscuit", "cookie")
_DRINK_SERVINGS = ("glass", "tall glass", "tea cup", "mug", "bottle")


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(w)}s?\b", text) for w in words)


def looks_liquid(name: str, serving_unit: str | None = None,
                 quantity_unit: str | None = None) -> bool:
    """Best guess from the food's name, its serving unit (INDB) or pack unit (Open Food Facts)."""
    pack_unit = (quantity_unit or "").strip().lower()
    if pack_unit in ("ml", "l", "cl", "dl"):
        return True
    if pack_unit in ("g", "kg"):  # sold by weight: tea leaves, coffee powder, chips
        return False
    text = _INGREDIENT_PHRASE.sub(" ", (name or "").lower())
    if _has(text, _DRY_MIX):
        return False
    if _has(text, _ALWAYS_DRINK):
        return True
    if _has(text, _SOLID_WORDS):
        return False
    if (serving_unit or "").strip().lower() in _DRINK_SERVINGS:
        return True
    return _has(text, _DRINK_WORDS)


def unit_label(unit: str, grams: float, is_liquid: bool) -> str:
    """How a unit reads in the picker: 'glass (250 ml)', 'idli (25.1 g)', 'grams', 'ml'."""
    if unit == "g":
        return "grams"
    if unit == "ml":
        return "ml"
    return f"{unit} ({grams:g} {'ml' if is_liquid else 'g'})"
