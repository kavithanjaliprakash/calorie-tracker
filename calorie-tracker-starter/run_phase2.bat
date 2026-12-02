@echo off
REM Phase 2: create tables, load INDB, test lookups. Output goes to phase2_log.txt
cd /d "%~dp0"
call .venv\Scripts\activate.bat
(
  echo ===== %date% %time% =====
  echo ===== pip install =====
  python -m pip install -q -r requirements.txt
  echo ===== setup_db =====
  python scripts\setup_db.py
  echo ===== load_indb --commit =====
  python scripts\load_indb.py data\INDB.xlsx --commit
  echo ===== test_lookup =====
  python scripts\test_lookup.py
  echo ===== DONE =====
) > phase2_log.txt 2>&1
echo Finished. Results are in phase2_log.txt
timeout /t 5
