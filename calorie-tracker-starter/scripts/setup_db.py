"""Step 1: create the tables and load the unit-to-gram rules.

Run from the project folder:  python scripts/setup_db.py
Safe to run again: tables are only created if missing, unit rules are updated in place.
"""
import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db import connect  # noqa: E402


def main() -> None:
    schema = (ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    with connect() as conn, conn.cursor() as cur:
        cur.execute(schema)
        print("Tables ready: foods, units, food_logs, goals")

        rules = list(csv.DictReader(open(ROOT / "data" / "units.csv", encoding="utf-8")))
        for r in rules:
            match = r["name_match"].strip().lower() or None
            cur.execute(
                """
                DELETE FROM units WHERE food_id IS NULL AND food_type = %s
                  AND coalesce(name_match, '') = coalesce(%s, '') AND unit_name = %s
                """,
                (r["food_type"], match, r["unit_name"]),
            )
            cur.execute(
                "INSERT INTO units (food_type, name_match, unit_name, grams) VALUES (%s, %s, %s, %s)",
                (r["food_type"], match, r["unit_name"], float(r["grams"])),
            )
        print(f"Unit rules loaded: {len(rules)}")


if __name__ == "__main__":
    main()
