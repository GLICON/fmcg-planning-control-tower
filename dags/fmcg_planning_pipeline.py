"""Run the planning pipeline every Monday at 6am UK time, one task per step.

The steps and their order are the same as src/run_pipeline.py.
"""
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJECT = Path(__file__).resolve().parents[1]       # the project folder (this file is in dags/)
PYTHON = PROJECT / "fpct" / "bin" / "python"        # the project's Python, with all the packages
DBT = PROJECT / "fpct" / "bin" / "dbt"              # dbt is installed in the same environment


def run_script(task_id, script):
    """Make a task that runs one Python script from the project folder."""
    return BashOperator(task_id=task_id, bash_command=f"{PYTHON} {script}", cwd=str(PROJECT))


with DAG(
    dag_id="fmcg_planning_pipeline",
    schedule="0 6 * * 1",                                           # every Monday at 06:00
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/London"),  # UK time (GMT in winter, BST in summer)
    catchup=False,                                                  # don't go back and run missed Mondays
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5)},  # retry a failed task once, after 5 minutes
    tags=["fmcg", "planning"],
):
    load = run_script("load_raw_data", "src/pipeline/load_raw_data.py")
    fix = run_script("fix_master_data", "src/pipeline/fix_master_data.py")

    # dbt reads the SQL Server password from the environment, so load .env first
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"set -a && source .env && set +a && {DBT} build --project-dir dbt --profiles-dir dbt",
        cwd=str(PROJECT),
    )

    export = run_script("export_star_schema", "src/pipeline/export_star_schema.py")
    forecast = run_script("forecast_demand", "src/pipeline/forecast_demand.py")
    accuracy = run_script("check_forecast_accuracy", "src/pipeline/check_forecast_accuracy.py")
    inventory = run_script("check_inventory_health", "src/pipeline/check_inventory_health.py")
    excel = run_script("build_excel", "src/build_excel.py")
    ai_prompt = run_script("ai_prompt", "src/ai_assistant.py --dry-run")

    # The order: each step waits for the one before it to succeed
    load >> fix >> dbt_build >> export >> forecast >> [accuracy, inventory]
    [accuracy, inventory] >> excel
    [accuracy, inventory] >> ai_prompt