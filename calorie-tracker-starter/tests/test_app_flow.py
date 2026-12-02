"""Click-through tests of the Phase 3 screens with an in-memory fake database.

Run:  python -m pytest tests -q
No Neon or internet needed: services.db and the food search are replaced with fakes.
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
            verified=True, score=1.0)
IDLI = dict(food_id=2, name="Idli", brand=None, food_type="dish", net_weight_g=None,
            serving_g=D("25.1"), kcal_100g=D("137.5"), protein_100g=D("4.6"), carbs_100g=D("27"),
            sugar_100g=D("0.2"), fat_100g=D("0.4"), source="indb", verified=True, score=1.0)
CHAI = dict(food_id=3, name="Hot tea (Garam Chai)", brand=None, food_type="dish", net_weight_g=None,
            serving_g=D("210.5"), kcal_100g=D("16.1"), protein_100g=D("0.5"), carbs_100g=D("2.6"),
            sugar_100g=D("2.0"), fat_100g=D("0.4"), source="indb", verified=True, is_liquid=True,
            score=1.0)
# own=True: this food's own unit; own=False: a generic rule for its food type
RULES = {2: [{"unit_name": "idli", "grams": D("25.1"), "own": True},
             {"unit_name": "katori", "grams": D("150"), "own": False}],
         1: [{"unit_name": "piece", "grams": D("10"), "own": False}],
         3: [{"unit_name": "tea cup", "grams": D("210.5"), "own": True},
             {"unit_name": "katori", "grams": D("150"), "own": False}]}


@pytest.fixture()
def fake_db(monkeypatch):
    store: list[dict] = []

    def add_log(user, food, quantity, unit_name, eaten_at=None):
        options = db.unit_options(food, RULES[food["food_id"]])
        grams = db.grams_for(quantity, unit_name, options)
        n = db.nutrition_for(food, grams)
        row = dict(log_id=len(store) + 1, user_name=user, food_id=food["food_id"], name=food["name"],
                   brand=food["brand"], is_liquid=food.get("is_liquid", False), quantity=quantity, unit_name=unit_name, grams_eaten=grams,
                   eaten_at=dt.datetime.now(ui.IST), kcal=n["kcal"], protein_g=n["protein_g"],
                   carbs_g=n["carbs_g"], sugar_g=n["sugar_g"], fat_g=n["fat_g"])
        store.append(row)
        return row

    monkeypatch.setattr(ui, "find_foods", lambda q, limit=5: [f for f in (LAYS, IDLI, CHAI)
                                                              if q.lower()[:3] in f["name"].lower()])
    monkeypatch.setattr(db, "get_unit_options", lambda f: db.unit_options(f, RULES[f["food_id"]]))
    monkeypatch.setattr(db, "add_log", add_log)
    monkeypatch.setattr(db, "upgrade_schema", lambda: None)
    monkeypatch.setattr(db, "logs_for_day", lambda u, d: [r for r in store if r["user_name"] == u])
    def delete_log(user, log_id):
        store[:] = [r for r in store if r["log_id"] != log_id]

    monkeypatch.setattr(db, "delete_log", delete_log)
    monkeypatch.setattr(db, "get_goals", lambda u: dict(user_name=u, kcal_day=D("2000"),
                                                        protein_day=D("60"), sugar_max_day=D("35"),
                                                        fat_max_day=D("65")))
    ui.search.clear()
    ui.unit_options.clear()
    return store


def start(name="Kavitha") -> AppTest:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    at.run()
    at.text_input[0].input(name)
    at.button[0].click()
    at.run()
    return at


def test_welcome_asks_for_name(fake_db):
    at = AppTest.from_file(str(ROOT / "app.py"))
    at.run()
    assert at.title[0].value.endswith("Calorie Tracker")
    at.button[0].click().run()  # Start with no name
    assert "type a name" in at.warning[0].value


def test_name_opens_today_with_empty_day(fake_db):
    at = start("  Kavitha  ")
    assert at.session_state["user"] == "kavitha"
    assert at.title[0].value.startswith("Hi, Kavitha")
    assert "Nothing logged yet" in at.info[0].value


def test_log_pack_falls_back_to_serving(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("lays").run()
    assert at.selectbox[0].value == "serving"  # no pack weight -> serving is the default
    assert at.metric[0].value == "212"  # 40 g x 531 kcal/100 g
    at.button[0].click().run()  # Log it -> back to Today
    assert len(fake_db) == 1 and fake_db[0]["grams_eaten"] == 40.0
    assert at.title[0].value.startswith("Hi,")
    assert at.metric[0].value == "212 kcal"


def test_two_idlis_and_totals(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("idli").run()
    at.radio[0].set_value(0).run()
    at.selectbox[0].set_value("idli").run()
    at.number_input[0].set_value(2.0).run()
    assert at.metric[0].value == "69"  # 50.2 g of idli
    at.button[0].click().run()
    assert fake_db[0]["quantity"] == 2.0 and fake_db[0]["grams_eaten"] == 50.2
    assert at.metric[0].value == "69 kcal"
    assert at.metric[1].value == "1,931 kcal"  # left of 2000


def test_grams_unit_starts_at_100(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("idli").run()
    at.selectbox[0].set_value("g").run()
    assert at.number_input[0].value == 100.0
    assert at.metric[0].value == "138"  # 100 g of idli


def test_delete_entry(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("lays").run()
    at.button[0].click().run()
    # The test harness re-runs the page it last opened, so open Today explicitly
    # (in the real app, Log it already lands on Today).
    at.switch_page("views/today.py").run()
    delete = [b for b in at.button if b.key and b.key.startswith("del_")]
    delete[0].click().run()
    assert fake_db == []
    assert "Nothing logged yet" in at.info[0].value


def test_no_match_message(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("zzzz").run()
    assert "No match found" in at.warning[0].value


def test_over_limit_warning(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("lays").run()
    at.number_input[0].set_value(5.0).run()  # 5 servings = 200 g -> 66 g fat, over 65 g
    at.button[0].click().run()
    assert any("Over the fat limit" in c.value for c in at.caption)


def test_idli_defaults_to_idli_not_duplicate_serving(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("idli").run()
    assert at.selectbox[0].value == "idli"
    assert "serving" not in at.selectbox[0].options


def test_drink_uses_ml_units(fake_db):
    at = start()
    at.switch_page("views/add_food.py").run()
    at.text_input[0].input("tea").run()
    assert "kcal/100 ml" in at.radio[0].options[0]
    unit = at.selectbox[0]
    assert unit.value == "tea cup"
    assert "tea cup (210.5 ml)" in unit.options
    assert {"glass (250 ml)", "cup (200 ml)", "litre (1000 ml)", "ml"} <= set(unit.options)
    assert not any("katori" in o or o == "grams" for o in unit.options)
    at.selectbox[0].set_value("ml").run()
    assert at.number_input[0].value == 200.0
    assert at.metric[0].value == "32"  # 200 ml x 16.1 kcal/100 ml
    at.button[0].click().run()
    assert fake_db[0]["unit_name"] == "ml" and fake_db[0]["grams_eaten"] == 200.0
    at.switch_page("views/today.py").run()
    assert any("200 ml" in m.value for m in at.markdown)
