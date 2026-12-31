"""Entry point for Streamlit Community Cloud.

It just runs the main app (app.py in the project root).
The requirements.txt next to this file installs only what the app needs.
"""

import runpy
from pathlib import Path

app = Path(__file__).resolve().parents[2] / "app.py"
runpy.run_path(str(app), run_name="__main__")
