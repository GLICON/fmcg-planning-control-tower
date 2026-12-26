# Using this data in Power BI

**What's ready:** raw SAP-style data is cleaned and tested by dbt into a star schema, refreshed every Monday at 06:00 UK time.
Forecasts, forecast accuracy and inventory health results are produced on top of it.

**Where to get it:**
- SQL Server, database `fmcg_planning`, schema `analytics`: `fct_daily_flows` (one row per product per day),
  `dim_product` and `dim_date`. Join on `product` and `calendar_date`.
- Forecast and inventory results: CSV files in `outputs/`, joined on `product`.

**Definitions used in the app:** fill rate = delivered ÷ ordered; bias = (forecast − ordered) ÷ ordered.