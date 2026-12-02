"""Click-through tests of the app screens with an in-memory fake database.

Run:  python -m pytest tests -q
No Neon or internet needed: services.db and the food search are replaced with fakes.
Note: the test harness re-runs the page it last opened, so after an action that moves to
another page (Save, Add food), tests open that page explicitly with at.switch_page.
"""
from __future__ import annotations

import datetime as dt
import pathlib
import sys
from decimal import Decimal as D

import pytest
from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import db, ui  # noqa: E402

LAYS = dict(food_id=1, name="Lay's magic masala", brand="Pepsico", food_type="packaged",
            net_weight_g=None, serving_g=D("40"), kcal_100g=D("531"), protein_100g=D("6.6"),
            carbs_100g=D("51.9"), sugar_100g=D("1.6"), fat_100g=D("33"), source="off",
            verified=True, is_liquid=False, score=1.0)
IDLI = dict(food_id=2, name="Idli", brand=None, food_type="dish", net_weight_g=None,
            serving_g=D("25.1"), kcal_100g=D("137.5"), protein_100g=D("4.6"), carbs_100g=D("27"),
            sugar_100g=D("0.2"), fat_100g=D("0.4"), source="indb", verified=True, is_liquid=False,
            score=1.0)
CHAI = dict(food_id=3, name="Hot tea (Garam Chai)", brand=None, food_type="dish", net_weight_g=None,
            serving_g=D("210.5"), kcal_100g=D("16.1"), protein_100g=D("0.5"), carbs_100g=D("2.6"),
            sugar_100g=D("2.0"), fat_100g=D("0.4"), source="indb", verified=True, is_liquid=True,
            score=1.0)
FOODS = {f["food_id"]: f for f in (LAYS, IDLI, CHAI)}
# own=True: this food's own unit; own=False: a generic rule for its food type
RULES = {2: [{"unit_name": "idli", "grams": D("25.1"), "own": True},
             {"unit_name": "katori", "grams": D("150"), "own": False}],
         1: [{"unit_name": "piece", "grams": D("10"), "own": False}],
         3: [{"unit_name": "tea cup", "grams": D("210.5"), "own": True},
             {"unit_name": "katori", "grams": D("150"), "own": False}]}


@pytest.fixture()
def fake_db(monkeypatch):
    store: list[dict] = []
    goals: dict[str, dict] = {}

    def options(food):
        return db.unit_options(food, RULES[food["food_id"]])

    def add_log(user, food, quantity, unit_name, eaten_at=None):
        grams = db.grams_for(quantity, unit_name, options(food))
        n = db.nutrition_for(food, grams)
        row = dict(log_id=max([r["log_id"] for r in store], default=0) + 1, user_name=user,
                   food_id=food["food_id"], name=food["name"], brand=food["brand"],
                   is_liquid=food.get("is_liquid", False), quantity=quantity, unit_name=unit_name,
                   grams_eaten=grams, eaten_at=eaten_at or dt.datetime.now(ui.IST), kcal=n["kcal"],
                   protein_g=n["protein_g"], carbs_g=n["carbs_g"], sugar_g=n["sugar_g"], fat_g=n["fat_g"])
        store.append(row)
        return row

    def delete_log(user, log_id):
        row = next((r for r in store if r["log_id"] == log_id), None)
        store[:] = [r for r in store if r["log_id"] != log_id]
        return row

    def update_log(user, log_id, quantity, unit_name):
        row = next(r for r in store if r["log_id"] == log_id)
        food = FOODS[row["food_id"]]
        grams = db.grams_for(quantity, unit_name, options(food))
        row.update(quantity=quantity, unit_name=unit_name, grams_eaten=grams, **db.nutrition_for(food, grams))
        return row

    def recent_foods(user, limit=5):
        seen = {}
        for r in reversed(store):
            if r["user_name"] == user and r["food_id"] not in seen:
                seen[r["food_id"]] = dict(FOODS[r["food_id"]], quantity=r["quantity"], unit_name=r["unit_name"])
        return list(seen.values())[:limit]

    def daily_totals(user, start, end):
        out, d = [], start
        while d <= end:
            day_rows = [r for r in store if r["eaten_at"].astimezone(ui.IST).date() == d]
            out.append(dict(day=d, kcal=sum(r["kcal"] for r in day_rows), entries=len(day_rows)))
            d += dt.timedelta(days=1)
        return out

    def set_goals(user, kcal, protein, sugar, fat):
        goals[user] = dict(user_name=user, kcal_day=kcal, protein_day=protein, sugar_max_day=sugar,
                           fat_max_day=fat)
        return goals[user]

    monkeypatch.setattr(ui, "find_foods", lambda q, limit=5: [f for f in FOODS.values()
                                                              if q.lower()[:3] in f["name"].lower()])
    for name, fn in dict(
        get_unit_options=options, add_log=add_log, delete_log=delete_log, update_log=update_log,
        restore_log=lambda row: store.append(row) or row, recent_foods=recent_foods,
        daily_totals=daily_totals, set_goals=set_goals, upgrade_schema=lambda: None,
        has_goals=lambda u: u in goals, get_food=lambda i: FOODS[i],
        logs_for_day=lambda u, d: [r for r in store if r["user_name"] == u
                                   and r["eaten_at"].astimezone(ui.IST).date() == d],
        get_goals=lambda u: goals.get(u) or set_goals(u, D("2000"), D("60"), D("35"), D("65")),
    ).items():
        monkeypatch.setattr(db, name, fn)
    for cached in (ui.search, ui.unit_options, ui.food_by_id):
        cached.clear()
    return store


def start(name="Kavitha") -> AppTest:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    at.run()
    at.text_input[0].input(name)
    at.button[0].click()  # Start logging
    at.run()
    return at


def open_add(at: AppTest, query: str) -> AppTest:
    at.switch_page("views/add_food.py").run()
    at.text_input(key="af_query").input(query).run()
    return at


def pick(at: AppTest, food_id: int) -> AppTest:
    at.button(key=f"pick_{food_id}").click().run()
    return at


def save(at: AppTest) -> AppTest:
    at.button(key="af_save").click().run()
    at.switch_page("views/today.py").run()
    return at


def page_text(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def eaten(at: AppTest) -> str:
    """Calories shown in the middle of Today's ring."""
    text = page_text(at)
    start = text.index('font-size:2.1rem">') + len('font-size:2.1rem">')
    return text[start:text.index("</b>", start)]


# ---------------------------------------------------------------- welcome
def test_welcome_needs_a_name(fake_db):
    at = AppTest.from_file(str(ROOT / "app.py"))
    at.run()
    assert "Know what" in page_text(at)
    at.button[0].click().run()
    assert "Type your name" in at.warning[0].value


def test_welcome_saves_custom_targets(fake_db):
    at = AppTest.from_file(str(ROOT / "app.py"))
    at.run()
    at.text_input[0].input("Meera")
    at.number_input[0].set_value(1800)
    at.button[0].click().run()
    assert at.session_state["user"] == "meera"
    assert "Hi, Meera" in page_text(at)
    assert "of 1,800 kcal" in page_text(at)


def test_name_is_trimmed_and_lowercased_for_the_log(fake_db):
    at = start("  Kavitha  ")
    assert at.session_state["user"] == "kavitha"
    assert "Nothing logged yet" in page_text(at)


# ---------------------------------------------------------------- add food
def test_pack_without_weight_defaults_to_serving(fake_db):
    at = pick(open_add(start(), "lays"), 1)
    assert at.segmented_control[0].value == "serving"
    assert "212" in page_text(at)  # 40 g x 531 kcal/100 g
    save(at)
    assert fake_db[0]["grams_eaten"] == 40.0
    assert eaten(at) == "212"


def test_typing_2_idlis_prefills_quantity(fake_db):
    at = pick(open_add(start(), "2 idlis"), 2)
    assert at.segmented_control[0].value == "idli"
    assert at.number_input[0].value == 2.0
    save(at)
    assert fake_db[0]["quantity"] == 2.0 and fake_db[0]["grams_eaten"] == 50.2
    assert eaten(at) == "69"


def test_quick_amount_and_grams(fake_db):
    at = pick(open_add(start(), "idli"), 2)
    at.segmented_control[0].set_value("g").run()
    assert at.number_input[0].value == 100.0
    at.pills[0].set_value(200).run()
    assert at.number_input[0].value == 200.0
    save(at)
    assert fake_db[0]["unit_name"] == "g" and fake_db[0]["grams_eaten"] == 200.0


def test_drink_uses_ml_units(fake_db):
    at = open_add(start(), "tea")
    assert "kcal/100 ml" in at.button(key="pick_3").label
    pick(at, 3)
    seg = at.segmented_control[0]
    assert seg.value == "tea cup"
    assert "ml" in seg.options and "g" not in seg.options
    at.segmented_control[0].set_value("ml").run()
    assert at.number_input[0].value == 200.0
    save(at)
    assert fake_db[0]["unit_name"] == "ml" and fake_db[0]["grams_eaten"] == 200.0
    assert "200 ml" in page_text(at)


def test_not_this_switches_food(fake_db):
    at = pick(open_add(start(), "i"), 1)  # "i" matches all three fake foods
    at.button(key="alt_2").click().run()
    assert "Idli" in page_text(at)


def test_no_match_message(fake_db):
    at = open_add(start(), "zzzz")
    assert "No match found" in at.warning[0].value


def test_recent_food_one_tap(fake_db):
    at = save(pick(open_add(start(), "2 idlis"), 2))
    at.switch_page("views/add_food.py").run()
    at.button(key="recent_2").click().run()
    assert len(fake_db) == 2 and fake_db[1]["quantity"] == 2.0


# ---------------------------------------------------------------- today
def test_delete_then_undo(fake_db):
    at = save(pick(open_add(start(), "lays"), 1))
    at.button(key="open_1").click().run()  # tap the entry -> edit sheet
    at.button(key="del_1").click().run()
    assert fake_db == [] and "Nothing logged yet" in page_text(at)
    at.button(key="undo_btn").click().run()
    assert len(fake_db) == 1 and eaten(at) == "212"


def test_edit_amount(fake_db):
    at = save(pick(open_add(start(), "lays"), 1))
    at.button(key="open_1").click().run()  # tap the entry -> edit sheet
    at.number_input(key="eq_1_serving").set_value(2.0).run()
    at.button(key="es_1").click().run()
    assert fake_db[0]["grams_eaten"] == 80.0
    assert eaten(at) == "425"


def test_over_limit_badge(fake_db):
    at = pick(open_add(start(), "lays"), 1)
    at.number_input[0].set_value(5.0).run()  # 200 g -> 66 g fat, over the 65 g limit
    save(at)
    assert "Over limit by 1 g" in page_text(at)


def test_previous_day_logging(fake_db):
    at = start()
    at.button(key="day_prev").click().run()
    yesterday = ui.today_ist() - dt.timedelta(days=1)
    at = pick(open_add(at, "lays"), 1)
    assert at.button(key="af_save").label.startswith("Add to ")
    save(at)
    assert fake_db[0]["eaten_at"].date() == yesterday


# ---------------------------------------------------------------- history & goals
def test_history_and_goal_save(fake_db):
    at = save(pick(open_add(start(), "lays"), 1))
    at.switch_page("views/history.py").run()
    assert "Calories, last 7 days" in page_text(at)
    at.number_input[0].set_value(1500)
    next(b for b in at.button if b.label == "Save goals").click().run()
    at.switch_page("views/today.py").run()
    assert "of 1,500 kcal" in page_text(at)


def test_entries_grouped_by_meal_with_emoji(fake_db):
    at = start()
    at = pick(open_add(at, "tea"), 3)
    at.button(key="af_save").click().run()
    at.switch_page("views/today.py").run()
    meal = ui.meal_of(fake_db[0]["eaten_at"])
    assert f"<b>" in page_text(at) and meal in page_text(at)
    assert "☕" in page_text(at)
