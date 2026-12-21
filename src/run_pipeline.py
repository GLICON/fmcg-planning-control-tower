"""Rerun the whole planning cycle with one command, without Airflow.
"""

import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT = Path(__file__).resolve().parents[1]       # the project folder, wherever the script is started from
load_dotenv(PROJECT / ".env")                        # dbt needs MSSQL_SA_PASSWORD from .env
PYTHON = sys.executable                              # the Python running this script (fpct)
DBT = str(Path(sys.executable).parent / "dbt")       # dbt is installed in the same environment

STEPS = [
    [PYTHON, "src/pipeline/load_raw_data.py"],
    [PYTHON, "src/pipeline/fix_master_data.py"],
    [DBT, "build", "--project-dir", "dbt", "--profiles-dir", "dbt"],   # dbt models and data tests
    [PYTHON, "src/pipeline/export_star_schema.py"],
    [PYTHON, "src/pipeline/forecast_demand.py"],
    [PYTHON, "src/pipeline/check_forecast_accuracy.py"],
    [PYTHON, "src/pipeline/check_inventory_health.py"],
    [PYTHON, "src/build_excel.py"],
    [PYTHON, "src/ai_assistant.py", "--dry-run"],
]

for step in STEPS:
    print("Running:", " ".join(step[1:]))
    subprocess.run(step, cwd=PROJECT, check=True)    # check=True: stop if a step fails
print("Done. Open the app with: streamlit run app.py")