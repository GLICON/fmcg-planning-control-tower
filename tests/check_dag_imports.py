"""Fail if Airflow cannot load a DAG in dags/ (run in CI after installing Airflow)."""
from airflow.models import DagBag

dag_bag = DagBag(dag_folder="dags")
if dag_bag.import_errors:
    raise SystemExit(f"DAG import errors: {dag_bag.import_errors}")
print(f"Loaded {len(dag_bag.dags)} DAG(s): {sorted(dag_bag.dag_ids)}")