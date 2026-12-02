"""Start the app on this computer: click Run Python File in VS Code (or: python run_app.py).

It opens in your browser at http://localhost:8501 (or the next free port, e.g. 8502, if an
older copy is still running). Stop it with Ctrl+C in the terminal, or close that terminal.
"""
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
# Use the project's own virtual environment even when VS Code starts this with another Python.
VENV_PYTHON = HERE / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
python = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable
subprocess.run([python, "-m", "streamlit", "run", str(HERE / "app.py")], cwd=HERE)
