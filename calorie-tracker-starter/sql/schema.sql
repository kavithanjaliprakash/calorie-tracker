-- AI Calorie Tracker: database schema (Neon Postgres)
-- Run once with:  python scripts/setup_db.py
-- Safe to re-run: every statement uses IF NOT EXISTS.

-- Fuzzy text search ("lays magic masla" still finds "Lay's Magic Masala")
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Every food the app knows: packaged products, home dishes and raw foods.
-- Nutrition is always stored per 100 g (or 100 ml for drinks).
CREATE TABLE IF NOT EXISTS foods (
    food_id       SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    brand         TEXT,
    flavour       TEXT,
    food_type     TEXT NOT NULL CHECK (food_type IN ('packaged', 'dish', 'raw')),
    net_weight_g  NUMERIC,            -- whole pack, for packaged foods
    serving_g     NUMERIC,            -- one serving as printed on the label / recipe
    kcal_100g     NUMERIC,
    protein_100g  NUMERIC,
    carbs_100g    NUMERIC,
    sugar_100g    NUMERIC,
    fat_100g      NUMERIC,
    sodium_100g   NUMERIC,            -- in grams
    micros        JSONB,              -- vitamins/minerals where known, e.g. {"iron_mg": 2.1}
    source        TEXT NOT NULL CHECK (source IN ('off', 'indb', 'user_label')),
    source_ref    TEXT,               -- barcode for OFF, food code for INDB
    verified      BOOLEAN NOT NULL DEFAULT FALSE,
    is_liquid     BOOLEAN NOT NULL DEFAULT FALSE,  -- drinks: logged in ml (1 ml counted as 1 g)
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source, source_ref)
);
-- Added in Phase 3 for databases created before the column existed
ALTER TABLE foods ADD COLUMN IF NOT EXISTS is_liquid BOOLEAN NOT NULL DEFAULT FALSE;
CREATE INDEX IF NOT EXISTS foods_name_trgm  ON foods USING gin (name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS foods_brand_trgm ON foods USING gin (brand gin_trgm_ops);

-- How many grams one unit weighs. Three kinds of row, most specific wins:
--   food_id set                      -> that one food only (e.g. a user-added pack)
--   food_type + name_match           -> any food of that type whose name contains the text
--                                       (e.g. dish + 'idli' -> 1 idli = 40 g); also covers
--                                       foods added later, such as packs cached from Open Food Facts
--   food_type, name_match NULL       -> default for that type (e.g. 1 katori of any dish = 150 g)
-- 'pack' and 'serving' need no rows: they come from foods.net_weight_g / serving_g.
CREATE TABLE IF NOT EXISTS units (
    unit_id     SERIAL PRIMARY KEY,
    food_id     INTEGER REFERENCES foods(food_id) ON DELETE CASCADE,
    food_type   TEXT CHECK (food_type IN ('packaged', 'dish', 'raw')),
    name_match  TEXT,                  -- lower-case text to look for in the food's name
    unit_name   TEXT NOT NULL,
    grams       NUMERIC NOT NULL CHECK (grams > 0),
    CHECK (food_id IS NOT NULL OR food_type IS NOT NULL)
);
CREATE UNIQUE INDEX IF NOT EXISTS units_per_food ON units (food_id, unit_name) WHERE food_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS units_per_rule ON units (food_type, coalesce(name_match, ''), unit_name)
    WHERE food_id IS NULL;

-- One row per thing a user ate. Nutrition is calculated for grams_eaten and
-- stored on the row, so totals stay fixed even if the food is corrected later.
CREATE TABLE IF NOT EXISTS food_logs (
    log_id       SERIAL PRIMARY KEY,
    user_name    TEXT NOT NULL,
    food_id      INTEGER NOT NULL REFERENCES foods(food_id),
    eaten_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    quantity     NUMERIC NOT NULL,     -- e.g. 2
    unit_name    TEXT NOT NULL,        -- e.g. 'idli', 'pack', 'g'
    grams_eaten  NUMERIC NOT NULL,
    kcal         NUMERIC,
    protein_g    NUMERIC,
    carbs_g      NUMERIC,
    sugar_g      NUMERIC,
    fat_g        NUMERIC
);
CREATE INDEX IF NOT EXISTS food_logs_user_time ON food_logs (user_name, eaten_at);

-- Daily goals per user (defaults match the Welcome screen).
CREATE TABLE IF NOT EXISTS goals (
    user_name      TEXT PRIMARY KEY,
    kcal_day       NUMERIC NOT NULL DEFAULT 2000,
    protein_day    NUMERIC NOT NULL DEFAULT 60,
    sugar_max_day  NUMERIC NOT NULL DEFAULT 35,
    fat_max_day    NUMERIC NOT NULL DEFAULT 65
);
