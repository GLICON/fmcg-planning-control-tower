{% docs __overview__ %}
# FMCG Planning Control Tower

This dbt project turns raw SAP-style tables into a tested star schema for weekly supply chain planning.
It runs as one task in the Airflow pipeline:
load → fix master data → **dbt build** → forecast → accuracy and inventory → app and Excel.

### Layers
| Layer | Models | Built as |
|---|---|---|
| Sources | MARA, MARC, VBAP, MSEG and dim_date in `dbo` | Tables (loaded by Python) |
| Staging | `stg_sap__*`: one model per source, with clear column names | Views |
| Marts | `fct_daily_flows`, `dim_product`, `dim_date` | Tables |

### Tests
13 data tests run on every `dbt build`: unique and not null keys, accepted values, a relationships test
from sales orders to the material master, and a test for one row per product per day.
If a test fails, the Airflow task fails and no forecast runs on bad data.

### How to explore
Use **Project → models** on the left to see each model's SQL, columns and tests.
Open the lineage graph (bottom right) to see how the data flows from sources to the marts and the apps.

Code: [github.com/GLICON/fmcg-planning-control-tower](https://github.com/GLICON/fmcg-planning-control-tower)
{% enddocs %}