"""Step 2: load the Indian Nutrient Databank (INDB) into the foods table.

1. Download the INDB Excel file from https://www.anuvaad.org.in/indian-nutrient-databank/
2. Save it as data/INDB.xlsx
3. First look without saving anything:   python scripts/load_indb.py data/INDB.xlsx
4. Check the column mapping it prints. If it looks right, save:
                                          python scripts/load_indb.py data/INDB.xlsx --commit

The script finds the columns by their names, so it shows you what it picked before
writing. If a column is picked wrongly, fix it in OVERRIDES below.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.liquids import looks_liquid  # noqa: E402

# If the automatic choice is wrong, put the exact Excel column name here, e.g. "kcal": "energy_kcal"
OVERRIDES: dict[str, str] = {}

# Recipe codes in INDB come from three sources; anything else is treated as a raw food.
# Check the counts printed by the dry run and adjust if needed.
RECIPE_CODE_PREFIXES = ("BFP", "ASC", "OSR")  # 376 + 490 + 148 = 1,014 recipes


def norm(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(col).lower()).strip("_")


def pick(cols: list[str], *, must: tuple[str, ...], avoid: tuple[str, ...] = ()) -> str | None:
    for c in cols:
        n = norm(c)
        if all(m in n for m in must) and not any(a in n for a in avoid):
            return c
    return None


def detect_columns(cols: list[str]) -> dict[str, str | None]:
    found = {
        "code": pick(cols, must=("code",)),
        "name": pick(cols, must=("name",)),
        "kcal": pick(cols, must=("energy", "kcal"), avoid=("unit_serving",)) or pick(cols, must=("enerc",)) or pick(cols, must=("kcal",)),
        "protein": pick(cols, must=("protein",), avoid=("unit_serving",)),
        "carbs": pick(cols, must=("carb",), avoid=("unit_serving",)) or pick(cols, must=("choavl",)),
        # INDB only has free (added) sugar, not total sugar: natural sugar in milk/fruit is not counted.
        "sugar": pick(cols, must=("sugar",), avoid=("unit_serving",)),
        "fat": pick(cols, must=("fat",), avoid=("fatty", "sfa", "mufa", "pufa", "sat", "trans", "unit_serving")),
        "sodium_mg": pick(cols, must=("sodium",), avoid=("unit_serving",)),
        # INDB gives each recipe a serving unit (e.g. "idli", "tea cup") and the kcal in one serving.
        "serving_unit": pick(cols, must=("servings_unit",)),
        "serving_kcal": pick(cols, must=("unit_serving", "energy", "kcal")),
    }
    found.update(OVERRIDES)
    return found


def to_num(v) -> float | None:
    try:
        f = float(v)
        return None if pd.isna(f) else f
    except (TypeError, ValueError):
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("excel", help="path to the INDB Excel file")
    ap.add_argument("--sheet", help="sheet name (default: the first sheet with a name column)")
    ap.add_argument("--commit", action="store_true", help="actually write to the database")
    args = ap.parse_args()

    sheets = pd.read_excel(args.excel, sheet_name=None)
    print("Sheets in file:", ", ".join(f"{k} ({len(v)} rows)" for k, v in sheets.items()))
    if args.sheet:
        df = sheets[args.sheet]
    else:
        df = next(v for v in sheets.values() if pick(list(v.columns), must=("name",)))
    cols = [str(c) for c in df.columns]
    df.columns = cols
    m = detect_columns(cols)

    print("\nColumn mapping (check this!):")
    for k, v in m.items():
        print(f"  {k:10} -> {v}")
    missing = [k for k in ("name", "kcal", "protein", "carbs", "fat") if not m.get(k)]
    if missing:
        sys.exit(f"\nCould not find: {missing}. Add them to OVERRIDES at the top of this script.")

    used = {v for v in m.values() if v}
    # Per-100 g vitamins and minerals only (skip the per-serving copies and energy in kJ).
    micro_cols = [c for c in cols if c not in used and re.search(r"_(mg|ug|mcg|g)$", norm(c))
                  and not norm(c).startswith(("unit_serving", "energy"))
                  and pd.api.types.is_numeric_dtype(df[c])]

    foods = []
    for _, row in df.iterrows():
        name = str(row[m["name"]]).strip()
        kcal = to_num(row[m["kcal"]])
        if not name or name.lower() == "nan" or kcal is None:
            continue
        code = str(row[m["code"]]).strip() if m.get("code") else name
        is_recipe = code.upper().startswith(RECIPE_CODE_PREFIXES)
        sodium = to_num(row[m["sodium_mg"]]) if m.get("sodium_mg") else None
        micros = {norm(c): to_num(row[c]) for c in micro_cols if to_num(row[c]) is not None}
        # Grams in one serving = kcal per serving / kcal per 100 g x 100 (e.g. 1 idli = 25 g)
        serving_g, serving_unit = None, None
        if m.get("serving_unit") and m.get("serving_kcal"):
            unit = str(row[m["serving_unit"]]).strip().lower()
            s_kcal = to_num(row[m["serving_kcal"]])
            if unit and unit != "nan" and s_kcal and kcal > 0:
                serving_g, serving_unit = round(s_kcal / kcal * 100, 1), unit
        foods.append({
            "name": name,
            "brand": None,
            "flavour": None,
            "food_type": "dish" if is_recipe else "raw",
            "net_weight_g": None,
            "serving_g": serving_g,
            "serving_unit": serving_unit,
            "kcal_100g": kcal,
            "protein_100g": to_num(row[m["protein"]]),
            "carbs_100g": to_num(row[m["carbs"]]),
            "sugar_100g": to_num(row[m["sugar"]]) if m.get("sugar") else None,
            "fat_100g": to_num(row[m["fat"]]),
            "sodium_100g": sodium / 1000 if sodium is not None else None,  # mg -> g
            "micros": micros or None,
            "source": "indb",
            "source_ref": code,
            "verified": True,
            "is_liquid": looks_liquid(name, serving_unit),
        })

    dishes = sum(f["food_type"] == "dish" for f in foods)
    print(f"\nRows ready: {len(foods)}  (dishes: {dishes}, raw foods: {len(foods) - dishes})")
    print(f"Drinks (logged in ml): {sum(f['is_liquid'] for f in foods)}")
    print(f"Extra nutrient columns kept in 'micros': {len(micro_cols)}")
    with_serving = [f for f in foods if f["serving_g"]]
    print(f"Foods with a serving unit from INDB: {len(with_serving)}")
    examples = [f for f in foods if f["name"].lower() in ("idli", "hot tea (garam chai)", "plain dosa")] or with_serving[:3]
    for f in examples + foods[:2]:
        serving = f"1 {f['serving_unit']} = {f['serving_g']} g" if f["serving_g"] else "no serving unit"
        print("  e.g.", f["food_type"], "|", f["name"], "|", round(f["kcal_100g"], 1), "kcal/100g |", serving)

    if not args.commit:
        print("\nDry run only. Nothing was saved. Re-run with --commit to save.")
        return

    from services.db import connect, upsert_food

    with connect() as conn, conn.cursor() as cur:
        for i, f in enumerate(foods, 1):
            food_id = upsert_food(f, cur)
            if f["serving_unit"] and f["serving_g"]:
                # INDB's own serving size wins over the generic rules in units.csv
                cur.execute(
                    """
                    INSERT INTO units (food_id, unit_name, grams) VALUES (%s, %s, %s)
                    ON CONFLICT (food_id, unit_name) WHERE food_id IS NOT NULL
                    DO UPDATE SET grams = EXCLUDED.grams
                    """,
                    (food_id, f["serving_unit"], f["serving_g"]),
                )
            if i % 200 == 0:
                print(f"  saved {i}/{len(foods)}")
    print(f"Saved {len(foods)} INDB foods.")


if __name__ == "__main__":
    main()
