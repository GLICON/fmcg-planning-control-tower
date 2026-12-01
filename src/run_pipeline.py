"""Rerun the whole planning cycle with one command.   Run: python src/run_pipeline.py
(Start SQL Server first with: docker compose up -d)"""
import os, subprocess, sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])   # always run from the project folder, wherever it is started

# Run the four notebooks in order (like clicking "Run All" in each one)
for notebook in ["01_data_preparation", "02_demand_forecasting", "03_forecast_accuracy", "04_inventory_health"]:
    print("Running", notebook)
    subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute",
                    "--inplace", f"notebooks/{notebook}.ipynb"], check=True)   # check=True: stop if one fails

# Then rebuild the Excel workbook and the AI memo prompt
subprocess.run([sys.executable, "src/build_excel.py"], check=True)
subprocess.run([sys.executable, "src/ai_assistant.py", "--dry-run"], check=True)
print("Done. Open the app with: streamlit run app.py")

