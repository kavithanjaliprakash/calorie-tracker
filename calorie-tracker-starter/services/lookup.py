"""One function the app calls to find a food: our own table first, then Open Food Facts."""
from __future__ import annotations

from services import db, off_api

GOOD_MATCH = 0.6  # word-similarity score treated as a confident local match


def find_foods(query: str, limit: int = 5) -> list[dict]:
    """Return up to `limit` foods for the search box, best first.

    1. Search our foods table (INDB dishes, cached packs, user-added labels).
    2. If nothing there is a confident match, ask Open Food Facts (India only),
       save what it returns so the next search is local, and search again.
    """
    local = db.search_foods(query, limit)
    if local and float(local[0]["score"]) >= GOOD_MATCH:
        return local
    try:
        for food in off_api.search_india(query, limit):
            food["verified"] = db.passes_calorie_check(food)
            db.upsert_food(food)
    except Exception as exc:  # network trouble shouldn't break the search box
        print(f"Open Food Facts lookup failed: {exc}")
        return local
    return db.search_foods(query, limit)
