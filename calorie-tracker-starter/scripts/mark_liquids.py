"""One-time update for drinks: adds foods.is_liquid and marks the drinks already in Neon.

The app does this by itself on start-up; this script is for re-marking after editing
services/liquids.py.

Run:  python scripts/mark_liquids.py            (saves; also fine via VS Code's Run button)
      python scripts/mark_liquids.py --dry-run  (only shows what would change)
Safe to re-run. New foods are marked automatically when they're added.
Output is also saved to mark_liquids_log.txt.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db import _rows, connect, mark_drinks  # noqa: E402
from services.liquids import looks_liquid  # noqa: E402


LOG = ROOT / "mark_liquids_log.txt"
_lines: list[str] = []


def say(text: str) -> None:
    print(text)
    _lines.append(text)
    LOG.write_text("\n".join(_lines), encoding="utf-8")


def main() -> None:
    if "--dry-run" in sys.argv:
        foods = _rows("""
            SELECT f.food_id, f.name,
                   (SELECT u.unit_name FROM units u WHERE u.food_id = f.food_id LIMIT 1) AS serving_unit
            FROM foods f
        """)
        drinks = [f["name"] for f in foods if looks_liquid(f["name"], f["serving_unit"])]
        say(f"Foods: {len(foods)}  would be marked as drinks: {len(drinks)}")
        for name in drinks[:20]:
            say(f"  {name}")
        return
    with connect() as conn, conn.cursor() as cur:
        cur.execute("ALTER TABLE foods ADD COLUMN IF NOT EXISTS is_liquid BOOLEAN NOT NULL DEFAULT FALSE")
    say(f"Saved. Drinks marked: {mark_drinks()}")


if __name__ == "__main__":
    main()
