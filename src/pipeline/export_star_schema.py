"""Step 4 (after dbt build): read the tested star schema and save it for the next steps.

Run: python src/pipeline/export_star_schema.py
"""
import logging

import pandas as pd

from config import OUTPUTS, PROCESSED, get_engine

log = logging.getLogger(__name__)

# One row per product per day, with each product's group and sub-group from dim_product
FLOWS_SQL = """
    SELECT f.calendar_date AS [date], f.product, p.product_group, p.sub_group,
           f.ordered_units, f.ordered_tonnes, f.produced_units, f.issued_units, f.delivered_units
    FROM analytics.fct_daily_flows f
    JOIN analytics.dim_product p ON p.product = f.product
    ORDER BY f.product, f.calendar_date"""


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    OUTPUTS.mkdir(exist_ok=True)
    engine = get_engine()

    flows = pd.read_sql(FLOWS_SQL, engine)
    flows.to_parquet(PROCESSED / "daily_flows.parquet", index=False)
    flows.to_csv(OUTPUTS / "daily_flows.csv", index=False)               # copy for Power BI and the app

    # Active/Inactive status per product, and the plant of each product (MARC)
    status = pd.read_sql("SELECT product, product_group, status FROM analytics.dim_product", engine)
    status.to_parquet(PROCESSED / "product_status.parquet", index=False)
    pd.read_sql("SELECT * FROM dbo.MARC", engine).to_parquet(PROCESSED / "marc.parquet", index=False)

    fill_rate = flows["delivered_units"].sum() / flows["ordered_units"].sum() * 100
    log.info(f"{flows['product'].nunique()} products, {flows['date'].nunique()} days, "
             f"{len(flows):,} product-days, fill rate {fill_rate:.1f}%")
    log.info(f"Status: {status['status'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()