"""Open Food Facts: search packaged foods sold in India.

Rules from Open Food Facts: send a custom User-Agent, and keep search to
10 requests a minute (product-by-barcode reads allow 100 a minute).
"""
from __future__ import annotations

import time
from collections import deque

import requests

from services.config import get_secret
from services.liquids import looks_liquid

BASE = "https://world.openfoodfacts.org"
SEARCH_LIMIT_PER_MIN = 10
_recent_searches: deque[float] = deque()


def _headers() -> dict:
    agent = get_secret("OFF_USER_AGENT", "CalorieTrackerDemo/0.1 (portfolio project)")
    return {"User-Agent": agent}


def _wait_for_search_slot() -> None:
    """Sleep if we've already made 10 searches in the last 60 seconds."""
    now = time.monotonic()
    while _recent_searches and now - _recent_searches[0] > 60:
        _recent_searches.popleft()
    if len(_recent_searches) >= SEARCH_LIMIT_PER_MIN:
        time.sleep(60 - (now - _recent_searches[0]) + 0.5)
    _recent_searches.append(time.monotonic())


def _num(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalise(product: dict) -> dict | None:
    """Turn an Open Food Facts product into a row for our foods table. None if no calories."""
    n = product.get("nutriments") or {}
    kcal = _num(n.get("energy-kcal_100g"))
    if kcal is None and _num(n.get("energy_100g")) is not None:
        kcal = round(_num(n.get("energy_100g")) / 4.184, 1)  # kJ -> kcal
    if kcal is None or not product.get("product_name"):
        return None
    brand = (product.get("brands") or "").split(",")[0].strip() or None
    return {
        "name": product["product_name"].strip(),
        "brand": brand,
        "flavour": None,
        "food_type": "packaged",
        "net_weight_g": _num(product.get("product_quantity")),
        "serving_g": _num(product.get("serving_quantity")),
        "kcal_100g": kcal,
        "protein_100g": _num(n.get("proteins_100g")),
        "carbs_100g": _num(n.get("carbohydrates_100g")),
        "sugar_100g": _num(n.get("sugars_100g")),
        "fat_100g": _num(n.get("fat_100g")),
        "sodium_100g": _num(n.get("sodium_100g")),
        "micros": None,
        "source": "off",
        "source_ref": product.get("code"),
        # Drinks on Open Food Facts are per 100 ml and sold in ml / litres
        "is_liquid": looks_liquid(product["product_name"],
                                  quantity_unit=product.get("product_quantity_unit")),
    }


FIELDS = "code,product_name,brands,product_quantity,product_quantity_unit,serving_quantity,nutriments"
SEARCH_A_LICIOUS = "https://search.openfoodfacts.org/search"
INDIA_PREFIX = "890"  # GS1 barcode prefix for India


def _search_codes_new(query: str, limit: int) -> list[str]:
    """Search-a-licious: Open Food Facts' recommended full-text search. Returns barcodes.

    Its index has no country field (a countries_tags filter returns 400), so we search
    worldwide and put Indian barcodes (GS1 prefix 890) first.
    """
    params = {"q": query, "page_size": limit, "fields": "code,product_name,brands"}
    resp = requests.get(SEARCH_A_LICIOUS, params=params, headers=_headers(), timeout=20)
    resp.raise_for_status()
    codes = [h["code"] for h in resp.json().get("hits", []) if h.get("code")]
    return sorted(codes, key=lambda c: not c.startswith(INDIA_PREFIX))  # stable sort keeps score order


def _search_legacy(query: str, limit: int) -> list[dict]:
    """Legacy /cgi/search.pl (works, but often answers 503 when busy). Returns products."""
    params = {
        "search_terms": query,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": limit * 2,  # some results lack nutrition and get dropped
        "tagtype_0": "countries",
        "tag_contains_0": "contains",
        "tag_0": "india",
        "fields": FIELDS,
    }
    resp = requests.get(f"{BASE}/cgi/search.pl", params=params, headers=_headers(), timeout=20)
    resp.raise_for_status()
    return resp.json().get("products", [])


def search_india(query: str, limit: int = 5) -> list[dict]:
    """Search Open Food Facts for products sold in India. Returns normalised foods.

    1. Search-a-licious finds matching barcodes; each is then read with the product API
       (stable, 100 requests/min), which always carries full nutrition.
    2. If Search-a-licious is down, fall back to the legacy search, retrying once on a 503.
    """
    _wait_for_search_slot()
    try:
        foods = []
        for code in _search_codes_new(query, limit * 2):
            food = get_by_barcode(code)
            if food:
                foods.append(food)
            if len(foods) >= limit:
                break
        if foods:
            return foods
    except requests.RequestException as exc:
        print(f"Search-a-licious unavailable ({exc}); trying legacy search")

    for attempt in range(2):
        try:
            products = _search_legacy(query, limit)
            break
        except requests.HTTPError as exc:
            if attempt == 0 and exc.response is not None and exc.response.status_code == 503:
                time.sleep(3)
                continue
            raise
    foods = [f for f in (normalise(p) for p in products) if f]
    return foods[:limit]


def get_by_barcode(code: str) -> dict | None:
    resp = requests.get(f"{BASE}/api/v2/product/{code}", params={"fields": FIELDS},
                        headers=_headers(), timeout=20)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    data = resp.json()
    return normalise(data["product"]) if data.get("status") == 1 else None
