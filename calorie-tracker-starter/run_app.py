"""Start the app on this computer: click Run Python File in VS Code (or: python run_app.py).

It opens in your browser at http://localhost:8501. Stop it with Ctrl+C in the terminal,
or click the bin icon on the terminal.
"""
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
subprocess.run([sys.executable, "-m", "streamlit", "run", str(HERE / "app.py")], cwd=HERE)
