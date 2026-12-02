# AI Calorie Tracker

Photograph or name any food, packaged or home-cooked, and log calories, protein, fat and sugar for the amount you actually ate.

Status: Phase 2 (data layer). The app still shows the Phase 0 setup check page.

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then fill in values
streamlit run app.py
```

## Structure

- `app.py`: home / today screen
- `pages/`: add food, history, goals
- `services/`: gemini.py, off_api.py, db.py
- `data/`: units.csv, INDB extract

## Phase 2: set up the data layer

Run these from the project folder with the virtual environment switched on:

```bash
python -m pip install -r requirements.txt      # adds openpyxl for the INDB Excel file
python scripts/setup_db.py                     # creates tables + loads unit rules (safe to re-run)
python scripts/load_indb.py data/INDB.xlsx     # dry run: check the column mapping it prints
python scripts/load_indb.py data/INDB.xlsx --commit
python scripts/test_lookup.py                  # 1 pack of Lay's Magic Masala, 2 idlis
```

Download the INDB Excel file from https://www.anuvaad.org.in/indian-nutrient-databank/ and save it as `data/INDB.xlsx`.

### What's where

- `sql/schema.sql`: tables foods, units, food_logs, goals
- `data/units.csv`: grams per unit (katori, idli, roti...). Edit and re-run `setup_db.py`
- `services/db.py`: search foods, unit options, log food, daily totals, goals
- `services/off_api.py`: Open Food Facts search (India only, 10 searches/min)
- `services/lookup.py`: `find_foods()` searches the local table first, then Open Food Facts, and caches results
