"""Database helpers: search foods, work out grams, log what was eaten, sum it up."""
from __future__ import annotations

import datetime as dt
from contextlib import contextmanager

import psycopg2
import psycopg2.extras

from services.config import get_secret
from services.liquids import LIQUID_UNITS, looks_liquid

TIME_ZONE = "Asia/Kolkata"  # days start and end at midnight India time
NUTRIENTS = ("kcal", "protein", "carbs", "sugar", "fat")


# ---------------------------------------------------------------- connection
@contextmanager
def connect():
    url = get_secret("NEON_DATABASE_URL")
    if not url:
        raise RuntimeError(
            "NEON_DATABASE_URL is missing. Add it to .streamlit/secrets.toml in the project folder "
            "(the file is empty or the line is missing), then run this again."
        )
    conn = psycopg2.connect(url)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _rows(sql: str, params: tuple | dict = ()) -> list[dict]:
    with connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()] if cur.description else []


# ---------------------------------------------------------------- pure maths (no database)
def nutrition_for(food: dict, grams: float) -> dict:
    """Nutrition for the amount eaten. food holds per-100 g values."""
    factor = float(grams) / 100.0
    return {
        "kcal": round(float(food.get("kcal_100g") or 0) * factor, 1),
        "protein_g": round(float(food.get("protein_100g") or 0) * factor, 1),
        "carbs_g": round(float(food.get("carbs_100g") or 0) * factor, 1),
        "sugar_g": round(float(food.get("sugar_100g") or 0) * factor, 1),
        "fat_g": round(float(food.get("fat_100g") or 0) * factor, 1),
    }


def passes_calorie_check(food: dict, tolerance: float = 0.15) -> bool:
    """Do the macros add up? kcal should be within 15% of 4*protein + 4*carbs + 9*fat."""
    try:
        kcal = float(food["kcal_100g"])
        est = 4 * float(food["protein_100g"]) + 4 * float(food["carbs_100g"]) + 9 * float(food["fat_100g"])
    except (KeyError, TypeError, ValueError):
        return False
    if kcal <= 0 and est <= 0:
        return True  # e.g. water, black tea
    return abs(kcal - est) <= tolerance * max(kcal, est)


def unit_options(food: dict, unit_rows: list[dict]) -> dict[str, float]:
    """All units the quantity picker can offer for this food, as {unit_name: grams per unit}.

    Order of priority: pack/serving from the label, per-food units, then defaults
    for the food's type. Packaged foods never get katori/plate defaults.
    """
    options: dict[str, float] = {}
    if food.get("net_weight_g"):
        options["pack"] = float(food["net_weight_g"])
    if food.get("serving_g"):
        options["serving"] = float(food["serving_g"])
    # INDB stores a dish's serving as both serving_g and a named unit (1 idli = 25.1 g):
    # show the named unit only.
    own = {row["unit_name"]: float(row["grams"]) for row in unit_rows if row.get("own")}
    if "serving" in options and options["serving"] in own.values():
        del options["serving"]
    if food.get("is_liquid"):
        # Drinks: this food's own units (e.g. INDB's 'tall glass'), then glass/cup/litre/ml.
        # Generic dish units like katori or plate don't apply.
        for row in unit_rows:
            if row.get("own"):
                options.setdefault(row["unit_name"], float(row["grams"]))
        for unit, grams in LIQUID_UNITS.items():
            options.setdefault(unit, float(grams))
        return options
    for row in unit_rows:  # per-food rows first (they come sorted that way)
        options.setdefault(row["unit_name"], float(row["grams"]))
    options.setdefault("g", 1.0)
    return options


DEFAULT_UNIT_ORDER = ("pack", "serving")


def default_unit(options: dict[str, float]) -> str:
    """Unit the quantity picker starts on: pack, else serving, else the first
    food-specific unit (e.g. idli, katori, glass), else grams / ml."""
    for unit in DEFAULT_UNIT_ORDER:
        if unit in options:
            return unit
    return next((u for u in options if u not in ("g", "ml")), "ml" if "ml" in options else "g")


def resolve_unit(requested: str, options: dict[str, float]) -> tuple[str, str | None]:
    """Use the requested unit if this food has it; otherwise fall back to the default.

    Returns (unit to use, note for the user or None). Example: a pack with no pack
    weight on Open Food Facts falls back to 'serving'.
    """
    if requested in options:
        return requested, None
    fallback = default_unit(options)
    if fallback in ("g", "ml"):
        word = "grams" if fallback == "g" else "ml"
        return fallback, f"'{requested}' size isn't known for this food. Enter the amount in {word}."
    return fallback, (f"'{requested}' weight isn't known for this food, "
                      f"so counting by {fallback} ({options[fallback]:g} g each) instead.")


def grams_for(quantity: float, unit_name: str, options: dict[str, float]) -> float:
    if unit_name not in options:
        raise ValueError(f"Unit '{unit_name}' is not available for this food: {sorted(options)}")
    return round(float(quantity) * options[unit_name], 1)


# ---------------------------------------------------------------- foods
def search_foods(query: str, limit: int = 5) -> list[dict]:
    """Fuzzy search on brand + name, best match first."""
    sql = """
        SELECT *, word_similarity(%(q)s, coalesce(brand, '') || ' ' || name) AS score
        FROM foods
        WHERE word_similarity(%(q)s, coalesce(brand, '') || ' ' || name) > 0.3
           OR (coalesce(brand, '') || ' ' || name) ILIKE '%%' || %(q)s || '%%'
        ORDER BY score DESC, verified DESC, length(name)
        LIMIT %(limit)s
    """
    return _rows(sql, {"q": query, "limit": limit})


def get_food(food_id: int) -> dict | None:
    rows = _rows("SELECT * FROM foods WHERE food_id = %s", (food_id,))
    return rows[0] if rows else None


def get_unit_options(food: dict) -> dict[str, float]:
    # Most specific first: this food's own rows, then name rules (longest match first,
    # so 'masala dosa' beats 'dosa'), then the defaults for its food_type.
    sql = """
        SELECT unit_name, grams, food_id IS NOT NULL AS own FROM units
        WHERE food_id = %(id)s
           OR (food_id IS NULL AND food_type = %(type)s
               AND (name_match IS NULL OR lower(%(name)s) LIKE '%%' || name_match || '%%'))
        ORDER BY (food_id IS NULL), (name_match IS NULL), length(coalesce(name_match, '')) DESC, unit_name
    """
    rows = _rows(sql, {"id": food["food_id"], "type": food["food_type"], "name": food["name"]})
    return unit_options(food, rows)


_FOOD_COLS = ["name", "brand", "flavour", "food_type", "net_weight_g", "serving_g",
              "kcal_100g", "protein_100g", "carbs_100g", "sugar_100g", "fat_100g",
              "sodium_100g", "micros", "source", "source_ref", "verified", "is_liquid"]
_UPSERT_SQL = f"""
    INSERT INTO foods ({", ".join(_FOOD_COLS)}) VALUES ({", ".join(["%s"] * len(_FOOD_COLS))})
    ON CONFLICT (source, source_ref) DO UPDATE SET
        {", ".join(f"{c} = EXCLUDED.{c}" for c in _FOOD_COLS if c not in ("source", "source_ref"))}
    RETURNING food_id
"""


def _food_values(food: dict) -> tuple:
    values = [food.get(c) for c in _FOOD_COLS]
    values[_FOOD_COLS.index("micros")] = psycopg2.extras.Json(food["micros"]) if food.get("micros") else None
    values[_FOOD_COLS.index("verified")] = bool(food.get("verified", False))
    values[_FOOD_COLS.index("is_liquid")] = bool(food.get("is_liquid", False))
    return tuple(values)


def upsert_food(food: dict, cur=None) -> int:
    """Insert a food, or update it if the same source + source_ref exists. Returns food_id.

    Pass an open cursor to save many foods over one connection (much faster).
    """
    if cur is not None:
        cur.execute(_UPSERT_SQL, _food_values(food))
        return cur.fetchone()[0]
    return _rows(_UPSERT_SQL, _food_values(food))[0]["food_id"]


# ---------------------------------------------------------------- logs
def add_log(user_name: str, food: dict, quantity: float, unit_name: str,
            eaten_at: dt.datetime | None = None) -> dict:
    options = get_unit_options(food)
    grams = grams_for(quantity, unit_name, options)
    n = nutrition_for(food, grams)
    sql = """
        INSERT INTO food_logs (user_name, food_id, eaten_at, quantity, unit_name, grams_eaten,
                               kcal, protein_g, carbs_g, sugar_g, fat_g)
        VALUES (%s, %s, coalesce(%s, now()), %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
    """
    return _rows(sql, (user_name, food["food_id"], eaten_at, quantity, unit_name, grams,
                       n["kcal"], n["protein_g"], n["carbs_g"], n["sugar_g"], n["fat_g"]))[0]


def delete_log(user_name: str, log_id: int) -> dict | None:
    """Delete one entry. Returns the deleted row so it can be restored (Undo)."""
    rows = _rows("DELETE FROM food_logs WHERE log_id = %s AND user_name = %s RETURNING *",
                 (log_id, user_name))
    return rows[0] if rows else None


def restore_log(row: dict) -> dict:
    """Put back an entry removed with delete_log (same time and amounts)."""
    sql = """
        INSERT INTO food_logs (user_name, food_id, eaten_at, quantity, unit_name, grams_eaten,
                               kcal, protein_g, carbs_g, sugar_g, fat_g)
        VALUES (%(user_name)s, %(food_id)s, %(eaten_at)s, %(quantity)s, %(unit_name)s, %(grams_eaten)s,
                %(kcal)s, %(protein_g)s, %(carbs_g)s, %(sugar_g)s, %(fat_g)s)
        RETURNING *
    """
    return _rows(sql, row)[0]


def update_log(user_name: str, log_id: int, quantity: float, unit_name: str) -> dict | None:
    """Change how much was eaten for one entry; nutrition is recalculated."""
    found = _rows("SELECT food_id FROM food_logs WHERE log_id = %s AND user_name = %s", (log_id, user_name))
    if not found:
        return None
    food = get_food(found[0]["food_id"])
    grams = grams_for(quantity, unit_name, get_unit_options(food))
    n = nutrition_for(food, grams)
    sql = """
        UPDATE food_logs SET quantity = %s, unit_name = %s, grams_eaten = %s,
               kcal = %s, protein_g = %s, carbs_g = %s, sugar_g = %s, fat_g = %s
        WHERE log_id = %s AND user_name = %s
        RETURNING *
    """
    return _rows(sql, (quantity, unit_name, grams, n["kcal"], n["protein_g"], n["carbs_g"],
                       n["sugar_g"], n["fat_g"], log_id, user_name))[0]


def recent_foods(user_name: str, limit: int = 5) -> list[dict]:
    """Foods this person logs most often (then most recently), with the amount they last had."""
    sql = """
        SELECT f.*, c.times, last.quantity, last.unit_name, last.grams_eaten, last.kcal AS last_kcal
        FROM (SELECT food_id, count(*) AS times, max(eaten_at) AS last_at
              FROM food_logs WHERE user_name = %(u)s GROUP BY food_id) c
        JOIN foods f USING (food_id)
        JOIN LATERAL (SELECT quantity, unit_name, grams_eaten, kcal FROM food_logs l
                      WHERE l.user_name = %(u)s AND l.food_id = c.food_id
                      ORDER BY l.eaten_at DESC LIMIT 1) last ON true
        ORDER BY c.times DESC, c.last_at DESC
        LIMIT %(n)s
    """
    return _rows(sql, {"u": user_name, "n": limit})


def logs_for_day(user_name: str, day: dt.date) -> list[dict]:
    sql = f"""
        SELECT l.*, f.name, f.brand, f.is_liquid FROM food_logs l JOIN foods f USING (food_id)
        WHERE l.user_name = %s AND (l.eaten_at AT TIME ZONE '{TIME_ZONE}')::date = %s
        ORDER BY l.eaten_at
    """
    return _rows(sql, (user_name, day))


def daily_totals(user_name: str, start: dt.date, end: dt.date) -> list[dict]:
    """One row per day between start and end (inclusive), days with no logs included as zero."""
    sql = f"""
        SELECT d::date AS day,
               coalesce(sum(l.kcal), 0)      AS kcal,
               coalesce(sum(l.protein_g), 0) AS protein_g,
               coalesce(sum(l.carbs_g), 0)   AS carbs_g,
               coalesce(sum(l.sugar_g), 0)   AS sugar_g,
               coalesce(sum(l.fat_g), 0)     AS fat_g,
               count(l.log_id)               AS entries
        FROM generate_series(%s::date, %s::date, interval '1 day') AS d
        LEFT JOIN food_logs l
               ON l.user_name = %s AND (l.eaten_at AT TIME ZONE '{TIME_ZONE}')::date = d::date
        GROUP BY d ORDER BY d
    """
    return _rows(sql, (start, end, user_name))


# ---------------------------------------------------------------- goals
DEFAULT_GOALS = {"kcal_day": 2000, "protein_day": 60, "sugar_max_day": 35, "fat_max_day": 65}


def has_goals(user_name: str) -> bool:
    return bool(_rows("SELECT 1 FROM goals WHERE user_name = %s", (user_name,)))


def get_goals(user_name: str) -> dict:
    sql = """
        INSERT INTO goals (user_name) VALUES (%s)
        ON CONFLICT (user_name) DO UPDATE SET user_name = EXCLUDED.user_name
        RETURNING *
    """
    return _rows(sql, (user_name,))[0]


def set_goals(user_name: str, kcal_day: float, protein_day: float,
              sugar_max_day: float, fat_max_day: float) -> dict:
    sql = """
        INSERT INTO goals (user_name, kcal_day, protein_day, sugar_max_day, fat_max_day)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (user_name) DO UPDATE SET kcal_day = EXCLUDED.kcal_day,
            protein_day = EXCLUDED.protein_day, sugar_max_day = EXCLUDED.sugar_max_day,
            fat_max_day = EXCLUDED.fat_max_day
        RETURNING *
    """
    return _rows(sql, (user_name, kcal_day, protein_day, sugar_max_day, fat_max_day))[0]


# ---------------------------------------------------------------- upgrades
def mark_drinks() -> int:
    """Set foods.is_liquid for every food from its name and serving unit. Returns the drink count."""
    foods = _rows("""
        SELECT f.food_id, f.name,
               (SELECT u.unit_name FROM units u WHERE u.food_id = f.food_id LIMIT 1) AS serving_unit
        FROM foods f
    """)
    drinks = [f["food_id"] for f in foods if looks_liquid(f["name"], f["serving_unit"])]
    _rows("UPDATE foods SET is_liquid = (food_id = ANY(%s))", (drinks,))
    return len(drinks)


def upgrade_schema() -> None:
    """Bring an older database up to date (safe to call on every app start).

    Phase 3: adds foods.is_liquid and marks the drinks already saved.
    """
    has_column = _rows("""
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'foods' AND column_name = 'is_liquid'
    """)
    if not has_column:
        _rows("ALTER TABLE foods ADD COLUMN IF NOT EXISTS is_liquid BOOLEAN NOT NULL DEFAULT FALSE")
        mark_drinks()
