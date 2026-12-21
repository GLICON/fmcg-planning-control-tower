"""Settings shared by all the pipeline scripts.

Values come from the .env file or the environment, so the same code runs on a laptop or inside Docker.
"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

# Folders
PROJECT = Path(__file__).resolve().parents[2]      # the project folder (two levels up from this file)
DATA = PROJECT / "data"
PROCESSED = DATA / "processed"                      # files passed from one step to the next
OUTPUTS = PROJECT / "outputs"                       # results for the app, Excel and Power BI
SQL = PROJECT / "sql"

# SQL Server settings, read from .env
load_dotenv(PROJECT / ".env")
MSSQL_HOST = os.getenv("MSSQL_HOST", "localhost")   # "sql2022" inside Docker
MSSQL_PORT = os.getenv("MSSQL_PORT", "1433")
DATABASE = "fmcg_planning"

# Every log message shows the time, e.g. "2026-12-11 06:00:01,123 INFO MARA: 40 rows"
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def get_engine(database=DATABASE):
    """Connect to a SQL Server database. The password comes from MSSQL_SA_PASSWORD in .env."""
    password = os.environ["MSSQL_SA_PASSWORD"]
    return create_engine(f"mssql+pymssql://sa:{password}@{MSSQL_HOST}:{MSSQL_PORT}/{database}")