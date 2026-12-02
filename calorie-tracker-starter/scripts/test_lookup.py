"""Step 3: check the data layer end to end (Phase 2 is done when both lookups work).

Run:  python scripts/test_lookup.py
Optional: python scripts/test_lookup.py "Haldiram aloo bhujia" "pack" 1
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import db  # noqa: E402
from services.lookup import find_foods  # noqa: E402


def show(query: str, unit: str, quantity: float) -> None:
    print(f"\n=== {quantity} {unit} of '{query}' ===")
    foods = find_foods(query)
    if not foods:
        print("No match found. (Packaged: is it on Open Food Facts? Dish: is INDB loaded?)")
        return
    for f in foods:
        print(f"  [{f['source']}] {f.get('brand') or ''} {f['name']}  "
              f"{f['kcal_100g']} kcal/100g  score={float(f['score']):.2f}")
    best = foods[0]
    options = db.get_unit_options(best)
    print("  Units offered:", ", ".join(f"{u} ({g:g} g)" for u, g in options.items()))
    print(f"  Default unit: {db.default_unit(options)}")
    unit, note = db.resolve_unit(unit, options)
    if note:
        print(f"  Note: {note}")
    grams = db.grams_for(quantity, unit, options)
    n = db.nutrition_for(best, grams)
    print(f"  -> {grams} g = {n['kcal']} kcal, {n['protein_g']} g protein, "
          f"{n['sugar_g']} g sugar, {n['fat_g']} g fat")


if __name__ == "__main__":
    if len(sys.argv) == 4:
        show(sys.argv[1], sys.argv[2], float(sys.argv[3]))
    else:
        show("Lay's Magic Masala", "pack", 1)
        show("idli", "idli", 2)
