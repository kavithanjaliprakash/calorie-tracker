@echo off
REM Quick check: food lookups only (Lay's from Open Food Facts, idli from INDB). Output: test_log.txt
cd /d "%~dp0"
call .venv\Scripts\activate.bat
(
  echo ===== %date% %time% =====
  python scripts\test_lookup.py
  python scripts\test_lookup.py "Haldiram aloo bhujia" pack 1
  echo ===== DONE =====
) > test_log.txt 2>&1
echo Finished. Results are in test_log.txt
timeout /t 5
