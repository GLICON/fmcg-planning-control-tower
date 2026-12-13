"""Step 1: load the raw SupplyGraph files into SQL Server as SAP-style tables.

Tables: MARA (material master), MARC (plant data), VBAP (sales order items),
MSEG (goods movements) and dim_date (calendar).
Run: python src/pipeline/load_raw_data.py
"""
import logging

import pandas as pd
from sqlalchemy import text

from config import DATA, DATABASE, get_engine

log = logging.getLogger(__name__)
FOLDER = DATA / "supplygraph" / "Raw Dataset" / "Homogenoeus"


def read_flow(file):
    """Read one daily file (one column per product) and turn it into one row per product per day."""
    wide = pd.read_csv(FOLDER / "Temporal Data" / file, parse_dates=["Date"])
    long = wide.melt(id_vars="Date", var_name="MATNR", value_name="qty")
    return long[long["qty"] > 0]                    # SAP only records days when something happened


def build_sap_tables():
    """Shape the raw files like SAP tables. Returns {table name: table}."""
    # Material master (MARA): product code, sub-group (MATKL) and product group (SPART)
    groups = pd.read_csv(FOLDER / "Nodes/Node Types (Product Group and Subgroup).csv")
    mara = groups.rename(columns={"Node": "MATNR", "Sub-Group": "MATKL", "Group": "SPART"}).drop_duplicates("MATNR")

    # Plant data (MARC): the first plant listed for each product
    plants = pd.read_csv(FOLDER / "Nodes/Nodes Type (Plant & Storage).csv")
    marc = plants.rename(columns={"Node": "MATNR", "Plant": "WERKS"}).drop_duplicates("MATNR")[["MATNR", "WERKS"]]
    marc["WERKS"] = marc["WERKS"].astype(str)

    # Sales order items (VBAP): demand in units (KWMENG) and tonnes (BRGEW)
    orders = read_flow("Unit/Sales Order.csv").rename(columns={"Date": "ERDAT", "qty": "KWMENG"})
    tonnes = read_flow("Weight/Sales Order .csv").rename(columns={"Date": "ERDAT", "qty": "BRGEW"})
    vbap = orders.merge(tonnes, on=["ERDAT", "MATNR"], how="left").fillna({"BRGEW": 0})

    # Goods movements (MSEG): one row per movement, with the SAP movement type (BWART)
    movements = {"101": "Unit/Production .csv",               # 101 = goods receipt from production
                 "311": "Unit/Factory Issue.csv",             # 311 = transfer out of the factory
                 "601": "Unit/Delivery To distributor.csv"}   # 601 = goods issue for delivery
    mseg = pd.concat([read_flow(f).assign(BWART=code) for code, f in movements.items()])
    mseg = mseg.rename(columns={"Date": "BUDAT_MKPF", "qty": "MENGE"})

    # Calendar: every day in the data, so days with no activity can show as 0
    dim_date = pd.DataFrame({"calendar_date": pd.date_range("2023-01-01", "2023-08-09")})

    return {"MARA": mara, "MARC": marc, "VBAP": vbap, "MSEG": mseg, "dim_date": dim_date}


def main():
    # Create the database the first time (connect to SQL Server's built-in "master" database to do it)
    master = get_engine("master").execution_options(isolation_level="AUTOCOMMIT")
    with master.connect() as con:
        con.execute(text(f"IF DB_ID('{DATABASE}') IS NULL CREATE DATABASE {DATABASE}"))

    # Load each table. if_exists="replace" makes the step safe to run again (no duplicate rows)
    engine = get_engine()
    for name, table in build_sap_tables().items():
        table.to_sql(name, engine, if_exists="replace", index=False, chunksize=200, method="multi")
        log.info(f"{name}: {len(table):,} rows")


if __name__ == "__main__":
    main()