# FMCG Planning Control Tower - Data Pipeline

**An end-to-end ELT data pipeline: SAP-style data → SQL Server → dbt → Python, orchestrated by Airflow,
containerised with Docker and tested in CI, delivering weekly demand forecasts and stock-risk alerts to FMCG planners.**

[![CI](https://github.com/GLICON/fmcg-planning-control-tower/actions/workflows/ci.yml/badge.svg)](https://github.com/GLICON/fmcg-planning-control-tower/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![SQL Server](https://img.shields.io/badge/SQL_Server-2022-CC2927?logo=microsoftsqlserver&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-1.12-FF694B?logo=dbt&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow-3.4-017CEE?logo=apacheairflow&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)

[What this shows](#what-this-shows-a-data-team) [Live app](https://fmcg-control-tower.streamlit.app) · [Architecture](#architecture) · [Data quality](#data-quality) · [Runbook](#when-a-run-fails) · [Design decisions](#design-decisions) · [Enterprise mapping](#how-this-maps-to-an-enterprise-fmcg-data-platform) · [Run it](#run-it)

> **The problem.** Every week, FMCG planners need to know which products will run short, which are overstocked and
> how far to trust the forecast. In many companies that answer comes from spreadsheets rebuilt by hand from SAP exports.
>
> **What this does.** One command, `docker compose up -d`, starts SQL Server and Airflow. Every Monday at 06:00 UK time
> a 9-task DAG loads SAP-style data, fixes master data, builds and tests a dbt star schema, forecasts the next 28 days
> of demand and refreshes the stock-risk outputs planners read in a web app and Excel, with CSVs ready for Power BI.
> A full run takes under a minute.

![Architecture](docs/images/architecture.drawio.png)

*Drawn in draw.io. The PNG has the diagram embedded: open it in draw.io to edit. Source: [`docs/diagrams/architecture.drawio`](docs/diagrams/architecture.drawio).*

**[▶ Open the live app](https://fmcg-control-tower.streamlit.app)**: the planners' view of the forecast, forecast accuracy and stock risks.
**[▶ Explore the data model: interactive dbt docs](https://glicon.github.io/fmcg-planning-control-tower/dbt/)**: lineage, SQL, columns and tests for every model.

## At a glance

| | |
|---|---|
| **19,526 rows** | loaded into 5 SAP-style tables: MARA, MARC, VBAP, MSEG and a calendar |
| **7 dbt models · 13 data tests** | staging views → star schema; `dbt build` passes 20 of 20 |
| **9 Airflow tasks** | weekly on UK time, one retry per task, dbt as its own task; a full run takes under a minute |
| **4 CI checks** | lint, 8 unit tests, `dbt parse` and an Airflow DAG import check, green in under a minute |
| **1 command** | rebuilds everything: `docker compose up -d`, or `python src/run_pipeline.py` without Airflow |

## What this shows a data team

| What a DE team needs | How this project does it | Look at |
|---|---|---|
| Orchestration | Airflow 3 DAG: 9 tasks with dependencies, retries and a UK-time schedule | [`dags/`](dags/fmcg_planning_pipeline.py) |
| ELT and data modelling | Raw SAP-style tables → dbt staging views → a star schema with a documented grain | [`dbt/models/`](dbt/models) · [dbt docs](https://glicon.github.io/fmcg-planning-control-tower/dbt/) |
| Data quality | 13 dbt tests and a Python gate; bad data fails the run before it reaches a forecast | [Data quality](#data-quality) |
| Safe reruns | Full refresh, `WHERE NOT EXISTS`, a fixed random seed: any task can be cleared and rerun | [Pipeline](#pipeline) |
| Testing | 8 pytest unit tests, including one that proves forecasts never use future data | [`tests/`](tests) |
| CI | GitHub Actions: 4 parallel checks on every pull request, green in under a minute | [`ci.yml`](.github/workflows/ci.yml) |
| Containers | A Dockerfile that extends the official Airflow image; Compose runs it next to SQL Server | [`Dockerfile`](Dockerfile) · [`docker-compose.yml`](docker-compose.yml) |
| Config and secrets | Settings from environment variables; `.env` is never committed and reaches containers only at runtime, never in the image | [`.env.example`](.env.example) |
| Observability | One timed log line per step in the Airflow task logs, and per-task status in the Airflow grid | [`src/pipeline/`](src/pipeline) |
| Operations | A runbook for failed runs, the project's limits stated openly, and how it maps to a company platform | [Runbook](#when-a-run-fails) · [Limitations](#known-limitations-and-next-steps) · [Enterprise mapping](#how-this-maps-to-an-enterprise-fmcg-data-platform) |
| Team workflow | `main` is protected: every change goes through a pull request with a description and green CI | [Pull requests](https://github.com/GLICON/fmcg-planning-control-tower/pulls?q=is%3Apr) |

## Architecture

The diagram above, layer by layer:

| Layer | What runs | Why this choice |
|---|---|---|
| Ingest | Python scripts load the CSVs into SAP-style tables; T-SQL checks and fixes master data | Raw data lands in the same shape an SAP team knows |
| Store and transform | SQL Server 2022; dbt builds staging views and a tested star schema in `analytics` | Transformations are SQL in Git, tested on every run |
| Analyse | Python reads the star schema: forecasting, accuracy and inventory health | ML and statistics stay in Python, on tested data |
| Serve | Streamlit app, Excel workbook, AI-drafted memo; CSVs ready for Power BI | Planners get the results in the tools they already use |
| Orchestrate | Airflow 3, one task per step, inside Docker Compose next to SQL Server | Scheduling, retries and a per-step view of every run |

This is **ELT**, not ETL. Data is **extracted** from the source files and **loaded** into SQL Server with only a light
reshape (wide CSVs into long SAP-style tables). The business logic is then **transformed** inside the database by dbt,
as SQL in Git, so every transformation is versioned, tested and rebuilt from the raw tables on each run.

Settings such as the database host and password come from environment variables, so the same code runs on a
laptop, in Docker and in CI.

## Pipeline

| # | Task | What it does | Safe to rerun? |
|---|---|---|---|
| 1 | `load_raw_data` | Reshapes the CSVs into SAP-style tables and writes them to SQL Server | Yes: tables are replaced |
| 2 | `fix_master_data` | Runs a T-SQL check, fixes the gap, checks again; fails the task if any issue is left | Yes: `WHERE NOT EXISTS` |
| 3 | `dbt_build` | Builds 4 staging views and 3 mart tables, then runs 13 data tests | Yes: models are rebuilt |
| 4 | `export_star_schema` | Saves the tested star schema to Parquet for the Python steps | Yes |
| 5 | `forecast_demand` | Backtests 4 methods on the last 28 days, then forecasts the next 28 | Yes: fixed random seed |
| 6 | `check_forecast_accuracy` | Weekly error, bias and tracking signal per product; Isolation Forest flags unusual days | Yes |
| 7 | `check_inventory_health` | Safety stock, reorder point, fill rate, FIFO ageing, ABC/XYZ, SAP MARC proposal | Yes |
| 8 | `build_excel` | Rebuilds the planning workbook | Yes |
| 9 | `ai_prompt` | Builds the KPI summary for the weekly memo; no data leaves the machine | Yes |

![Airflow run: all 9 tasks green](docs/images/airflow_dag.png)

Tasks 6 and 7 run side by side. Every task can be rerun on its own, so a failed Monday run is fixed by clearing
one task in Airflow, not by starting again.

## When a run fails

Every task logs what it did, so the first step is always the same: open the red task in the Airflow grid and read its log.

| What you see | Likely cause | What to do |
|---|---|---|
| `load_raw_data` fails with "connection reset" or a login timeout | SQL Server is still starting | Wait for "ready for client connections" in `docker logs sql2022`, then **Clear** the task |
| `fix_master_data` fails with issues left | A new master-data gap that the fix does not cover | Run `sql/01_check_master_data.sql` to see the rows, extend the fix, then Clear the task |
| `dbt_build` fails | A data test found bad rows, or a model has an error | The log names the failed test or model; reproduce it with `dbt build --select <model> --project-dir dbt --profiles-dir dbt` |
| A Python task fails | An upstream file is missing or a package changed | Check that the upstream task is green, then Clear the task with **Downstream** ticked |
| The DAG is missing from Airflow | The DAG file does not import | `docker exec airflow airflow dags list-import-errors`; CI's DAG import check catches this before merge |

Because every task is safe to rerun, fixing a failed run never needs a manual clean-up of half-written tables.

## Data model

| Layer | Model | Grain | Built as |
|---|---|---|---|
| Staging | `stg_sap__materials`, `stg_sap__sales_orders`, `stg_sap__goods_movements`, `stg_sap__calendar` | One per source table, renamed and typed | Views |
| Marts | `dim_product` | One row per product (41), with group and Active/Inactive status | Table |
| Marts | `dim_date` | One row per day (221) | Table |
| Marts | `fct_daily_flows` | One row per product per day (9,061): units and tonnes ordered, units produced, issued, delivered | Table |

The folders and names follow dbt's own project-structure guide: `staging/` and `marts/`, `stg_` / `fct_` / `dim_`.
Click through every model's lineage, SQL and tests in the [interactive dbt docs](https://glicon.github.io/fmcg-planning-control-tower/dbt/).

## Data quality

Bad data stops the pipeline before it reaches a forecast:

- **dbt tests on every run:** `unique` and `not_null` keys, `accepted_values` on product status and SAP movement types,
  a `relationships` test from sales orders to the material master, and a singular test for exactly one row per product per day.
- **A failing test fails the `dbt_build` task,** so the forecast and stock tasks never run on broken data.
- **A Python gate** in `fix_master_data` raises an error if the T-SQL check still finds issues after the fix.

It has already paid off: when the data was reloaded without the master-data fix, the `relationships` test failed on
171 rows, which is exactly what it is there to catch.

## Design decisions

| Decision | Why | At larger scale I would |
|---|---|---|
| SQL Server with SAP table names | FMCG planning runs on SAP, often on SQL Server; an SAP team reads MARA and VBAP without a mapping | Read from SAP directly (ODP or CDC) instead of files |
| dbt for transformations and tests | SQL in Git, tested on every run, lineage between models | Add incremental models once a full rebuild gets slow |
| Full refresh on every load | 19.5k rows rebuild in seconds, and a full refresh is naturally safe to rerun | Load only new days, using the posting date as a watermark |
| Scripts, not notebooks, in the pipeline | Run headless, one Airflow task each, plain functions that can be unit tested | — |
| `BashOperator` calling the project's own Python | Pipeline packages live in their own environment, so they never clash with Airflow's pinned versions (the Airflow image docs' pattern) | Run each task in its own container (`KubernetesPodOperator`) |
| Settings from environment variables | One codebase for laptop, Docker and CI; no secrets in Git | Use a secrets manager instead of `.env` |
| `airflow standalone` in one container | Enough for one weekly DAG, and easy to start | Use the official Compose setup with a Postgres metadata database and the Celery or Kubernetes executor |
| UK time zone via `pendulum` | 06:00 stays 06:00 through GMT and BST | — |
| The AI sees only summary KPIs | Company data stays private; the memo is a draft a planner checks | Use the company's approved model endpoint |

## How this maps to an enterprise FMCG data platform

The tools here run on a laptop, but each layer has a direct equivalent on the platforms FMCG companies use,
and the patterns carry over unchanged.

| Layer | This project | In an enterprise FMCG platform | What carries over |
|---|---|---|---|
| Source | SupplyGraph CSVs shaped like SAP tables | SAP S/4HANA or ECC: MARA, MARC, VBAP, MSEG and more | The same table names, keys and joins |
| Extract + load | Python `to_sql`, full refresh | SAP extraction through ODP or CDC connectors (e.g. Azure Data Factory, SAP Datasphere, Fivetran), loading only changes | Land raw data first, untouched, then transform (ELT) |
| Storage | SQL Server 2022 in Docker | A cloud warehouse or lakehouse: Databricks, Snowflake, Microsoft Fabric or SAP Datasphere | Raw and modelled data kept in separate schemas |
| Transform | dbt Core with `dbt-sqlserver` | dbt on the same platform (`dbt-databricks`, `dbt-snowflake`, `dbt-fabric`) | The same models, tests and staging → marts structure; mostly an adapter change |
| Orchestration | Airflow 3 `standalone` in Docker Compose | Managed Airflow (e.g. Astronomer, Amazon MWAA, Google Cloud Composer) or Airflow on Kubernetes | The same DAG: tasks, dependencies, retries and schedule |
| Analytics files | Parquet on local disk | Delta or Iceberg tables in the lakehouse | Columnar files read by the Python steps |
| Forecasting | Python scripts run by Airflow | The same code on platform compute, with models tracked in a registry such as MLflow | Backtesting, the leakage test and the accuracy metrics |
| Serving | Streamlit app, Excel workbook, CSVs | Power BI on the marts, with Excel still used by planners | The star schema the reports read |
| Data quality | dbt tests and a T-SQL gate | dbt tests plus freshness checks and alerts to an on-call channel | Bad data fails the run before it reaches a forecast |
| Secrets | `.env` file, never committed | A secrets manager such as Azure Key Vault or AWS Secrets Manager | No secrets in code or images |
| CI/CD | GitHub Actions: lint, tests, `dbt parse`, DAG import | The same checks, plus deployment to separate dev, test and prod environments | Every change goes through a pull request with green CI |

In practice, moving this to a company platform means swapping the storage, the dbt adapter and the loader.
The models, tests, DAG and planning logic stay the same.

## Tests and CI

GitHub Actions runs four checks on every push and pull request. They run in parallel and finish in under a minute
(lint 13s, dbt parse 22s, DAG import 32s, unit tests 55s).

| Check | What it catches |
|---|---|
| `ruff` + `yamllint` | Python style errors, and invalid or duplicated keys in YAML files such as `dbt_project.yml` and `docker-compose.yml` |
| `pytest` (8 tests) | Wrong maths in the planning functions (safety stock, reorder point, ABC class), wrong WAPE or bias, and forecast features that use future data |
| `dbt parse` | Broken dbt project files and model references, without connecting to a database |
| DAG import check | A DAG that Airflow cannot load |

The leakage test overwrites the 27 days before a date and checks that the date's forecast features do not change.

## Results for the business

A planning view on real data from an FMCG manufacturer in Bangladesh: 41 products, 221 days, 7.75 million units
ordered (Jan–Aug 2023).

| | |
|---|---|
| **98.7%** | of ordered units delivered across the network |
| **25.8%** | weekly forecast error with a blend of moving average and LightGBM, the best of four methods; it also halves the over-forecast (+4.7% vs +10.4%) |
| **3 products** | below 90% fill rate (71.0–88.0%) because production covered only 71–85% of their orders |
| **151.5%** | production vs orders for MAHS025K, leaving 63.8 days of cover |
| **99.4%** | of stock under 30 days old (FIFO ageing from production dates) |
| **2–3× normal demand** | before Ramadan (Feb–Mar 2023), found automatically by an Isolation Forest |

![Control tower overview](docs/images/app_overview.png)

| Forecast accuracy | Inventory health |
|---|---|
| ![](docs/images/app_accuracy.png) | ![](docs/images/app_inventory.png) |

[Recommendations](recommendations.md) · [AI memo](ai_memo_example.md) · [Excel workbook](excel/planning_workbook.xlsx) · [Power BI guide](docs/POWERBI.md) · [AI policy](docs/AI_POLICY.md)

## Challenges I solved

| Problem | What I did |
|---|---|
| A product had orders and stock movements but no material master (the source repeats the code `POP001L12P`) | Found it with a T-SQL check, created the missing record, and added a dbt `relationships` test so it is caught automatically |
| Inside Docker, SQL Server is `sql2022`, but `.env` says `localhost` for the laptop | Docker Compose's `environment:` overrides `env_file:`, and the dbt task reads settings from the environment rather than loading `.env` itself |
| The pipeline failed with "connection reset" right after `docker compose up` | SQL Server takes up to a minute to start under emulation on Apple Silicon; each task retries once after 5 minutes, and the run steps say to wait for "ready for client connections" first |
| A 4-week forecast can accidentally use data it would not have yet | Every LightGBM input is at least 28 days old, and a unit test checks it |
| Fridays (the weekly holiday in Bangladesh) have no orders, which skewed averages | Left Fridays out of demand statistics and used Thursday–Wednesday weeks |
| The SQL Server driver failed on Mac: Homebrew now installs OpenSSL 4, the driver needs 3 | Installed OpenSSL 3 and pointed the driver's folder to it |
| A failed `dbt build` showed only "dbt build failed", as the long log was cut off | Wrote a small helper that prints just the failed models and tests with their errors, so the cause shows in one screen |
| Sending company data to an outside AI is a privacy risk | Only summary KPIs are sent, every call is logged, and the memo is a draft a planner checks |

## How this project evolved

It started as a supply chain planning analysis in notebooks, with SQL views preparing the data. Midway through, I
took it towards production data engineering, one pull request at a time:

1. **dbt** replaced the SQL views, adding data tests and a star schema.
2. **Scripts** replaced the notebooks in the pipeline (`src/pipeline/`, one script per step, same results).
3. **Airflow** schedules the scripts, first as a local install, which is kept as a fallback.
4. **Docker Compose** runs Airflow next to SQL Server. The Airflow image extends the official one, following Airflow's
   "Extending the image" guide: system libraries installed as root, then a separate virtualenv for the pipeline's
   packages so they never clash with Airflow's pinned versions. A whitelist `.dockerignore` sends only
   `requirements.txt` to the build, so no data or secrets go into the image, and the full build takes under 3 minutes.
5. **GitHub Actions** checks every change: lint, tests, dbt parse and a DAG import check.

The commit history shows each step.

## Known limitations and next steps

What a reviewer should know, and what I would do about each:

| Limitation today | Next step |
|---|---|
| The dataset is a fixed extract, so each Monday run rebuilds the same 221 days | Load only new posting dates (a watermark) and make the dbt marts incremental |
| Failures show only in the Airflow UI | An `on_failure_callback` that posts to Slack or email |
| Nothing checks that the source data is fresh | dbt source freshness on the raw tables |
| The SQL is not linted | SQLFluff in CI, the same way ruff lints Python |
| One `airflow standalone` container on a laptop | The official Compose setup on a small cloud VM, so the schedule runs unattended |
| Secrets live in a local `.env` file | A secrets manager |
| The live app reads the CSVs saved in `outputs/`, so it shows the last committed run | Read straight from the warehouse once the pipeline runs on a server |

## Run it

**With Docker (Airflow + SQL Server):**

```bash
git clone https://github.com/GLICON/fmcg-planning-control-tower.git && cd fmcg-planning-control-tower
git clone https://github.com/ciol-researchlab/SupplyGraph.git data/supplygraph   # the raw data
cp .env.example .env              # add a SQL Server password
docker compose up -d --build      # SQL Server + Airflow; open http://localhost:8080 and trigger the DAG
```

![SQL Server and Airflow running in Docker Compose](docs/images/docker_compose.png)

**Without Airflow (one command, same steps):**

```bash
pip install -r requirements.txt
brew install openssl@3 && ln -sfn /opt/homebrew/opt/openssl@3 /opt/homebrew/opt/openssl   # Mac only
docker compose up -d sqlserver
python src/run_pipeline.py        # load, fix, dbt build, forecast, accuracy, inventory, Excel, AI prompt
streamlit run app.py              # open the control tower
```

**Run the checks locally:**

```bash
pip install pytest ruff yamllint
ruff check . && yamllint . && pytest -q
```

**Without Docker:** install Airflow 3.4 in its own environment (Airflow's Quick Start), load `.env`,
point `AIRFLOW__CORE__DAGS_FOLDER` at `dags/` and run `airflow standalone`. It is the same DAG file.

### Things to know

- **Apple Silicon Macs:** Docker Desktop shows an **AMD64** warning on the `sql2022` container. That is expected:
  Microsoft publishes SQL Server 2022 only for amd64, so `docker-compose.yml` sets `platform: linux/amd64` and it
  runs under Rosetta emulation. It works, but starts slower, so wait for "ready for client connections" in
  `docker logs sql2022` before running the pipeline. The `airflow` container runs natively on ARM. On an Intel/AMD
  server or in the cloud, SQL Server runs natively too.
- **Memory:** give Docker at least 6 GB (Docker Desktop → Settings → Resources); SQL Server and Airflow share it.
- **Port 8080:** stop any local `airflow standalone` before `docker compose up`, as both use port 8080.
- **New DAGs start paused:** switch `fmcg_planning_pipeline` on in the Airflow screen before Trigger does anything.
  With `catchup=False`, switching it on runs only the latest missed Monday, not every one.
- **Two Airflow logins:** the Docker Airflow has its own admin password
  (`docker exec airflow cat /opt/airflow/simple_auth_manager_passwords.json.generated`). If the browser shows
  401 Unauthorized, log in again in a private window.

## Repository layout

```text
dags/               Airflow DAG: 9 tasks, weekly, UK time
src/pipeline/       the pipeline, one script per step (what Airflow runs)
src/                run_pipeline.py · build_excel.py · ai_assistant.py
dbt/                staging models, star schema and data tests
sql/                T-SQL master-data check and fix
tests/              pytest unit tests and the DAG import check
.github/workflows/  CI: ruff, yamllint, pytest, dbt parse, DAG import
Dockerfile          Airflow image with a separate environment for the pipeline packages
docker-compose.yml  SQL Server + Airflow
ruff.toml · .yamllint · pytest.ini   lint and test settings
notebooks/          analysis write-up: 01 data preparation · 02 forecasting · 03 accuracy · 04 inventory health
app.py              Streamlit control tower (one page, six tabs)
outputs/            results used by the app, Excel and Power BI
excel/              planning_workbook.xlsx
docs/diagrams/      architecture diagram source (draw.io)
docs/dbt/           dbt docs site, published with GitHub Pages
docs/               AI policy, Power BI guide, screenshots
deploy/streamlit/   entry point and small requirements file for Streamlit Community Cloud
```

## Assumptions

- **SAP-style, not SAP:** tables follow SAP names and structure but are built from public data.
- **Stock is rebuilt** from production minus deliveries; opening stock is the minimum that keeps it above zero.
- **Lead time** = average days between production runs. **ABC** uses tonnes, as the data has no prices.
- **Ramadan and Eid** are likely causes read from the calendar, not confirmed by the company.

With live SAP data I would add stock from MARD, purchase-order lead times from EKKO/EKPO and production orders from AFKO/AFPO.

## References

<details>
<summary>Each file was written from the official documentation of the tool it uses (click to open)</summary>

The middle column shows the exact feature the code uses, so each doc can be matched to a line in the file.

| File | What the code uses | Doc page | Source |
|---|---|---|---|
| `docker-compose.yml` | `mssql/server:2022-latest` image, `ACCEPT_EULA`, `MSSQL_SA_PASSWORD`, port 1433 | [Run SQL Server Linux containers with Docker](https://learn.microsoft.com/en-us/sql/linux/quickstart-install-connect-docker) | Microsoft Learn |
| `docker-compose.yml` | `services:`, `ports:`, named `volumes:`, `${MSSQL_SA_PASSWORD}` read from `.env` | [Compose services](https://docs.docker.com/reference/compose-file/services/) · [Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) | Docker Docs |
| `Dockerfile` | `FROM apache/airflow`, `USER root` for `apt-get`, a separate `python -m venv /opt/airflow/venv` | [Extending the image](https://airflow.apache.org/docs/docker-stack/build-extending.html) | Apache Airflow docs |
| `Dockerfile` | `libltdl7 libkrb5-3 libgssapi-krb5-2` for the SQL Server driver on Debian | [mssql-python](https://github.com/microsoft/mssql-python) | Microsoft (GitHub) |
| `.github/workflows/ci.yml` | `on: push` / `pull_request`, parallel jobs, `actions/checkout`, `actions/setup-python` with `cache: pip` | [GitHub Actions](https://docs.github.com/en/actions) | GitHub Docs |
| `pytest.ini` · `tests/test_*.py` | `testpaths`, `pythonpath`, `pytest.approx` | [Configuration](https://docs.pytest.org/en/stable/reference/customize.html) | pytest docs |
| `ruff.toml` | `line-length`, `extend-exclude`, `select` | [Configuring Ruff](https://docs.astral.sh/ruff/configuration/) | Ruff docs |
| `.yamllint` | `extends: default`, `ignore`, rule settings | [yamllint configuration](https://yamllint.readthedocs.io/en/stable/configuration.html) | yamllint docs |
| `.env.example` | Variables read by `load_dotenv()` | [python-dotenv](https://github.com/theskumar/python-dotenv) | python-dotenv (GitHub) |
| `.gitignore` | Ignore patterns for `.env`, data and caches | [gitignore](https://git-scm.com/docs/gitignore) | Git documentation |
| `requirements.txt` | Package names and `>=` versions for `pip install -r` | [Requirements file format](https://pip.pypa.io/en/stable/reference/requirements-file-format/) | pip documentation |
| `.github/pull_request_template.md` | Template shown on every new pull request | [Creating a pull request template](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository) | GitHub Docs |
| `.streamlit/config.toml` | `[theme]` colours and `[server] headless` | [config.toml](https://docs.streamlit.io/develop/api-reference/configuration/config.toml) | Streamlit Docs |
| `sql/01_check_master_data.sql` · `sql/02_fix_master_data.sql` | `SELECT … UNION`, `INSERT … SELECT`, `WHERE NOT EXISTS` | [Transact-SQL reference](https://learn.microsoft.com/en-us/sql/t-sql/language-reference) | Microsoft Learn |
| `src/pipeline/config.py` · `load_raw_data.py` | `create_engine("mssql+pymssql://…")`, `text()`, `isolation_level="AUTOCOMMIT"` | [Microsoft SQL Server dialect](https://docs.sqlalchemy.org/en/20/dialects/mssql.html) | SQLAlchemy docs |
| `src/pipeline/load_raw_data.py` · `export_star_schema.py` | `read_csv`, `melt`, `to_sql(chunksize=200, method="multi")`, `read_sql`, `to_parquet` | [DataFrame.to_sql](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.to_sql.html) | pandas docs |
| `src/pipeline/config.py` | `load_dotenv()` and `os.getenv()` for the SQL Server host and password | [python-dotenv](https://github.com/theskumar/python-dotenv) | python-dotenv (GitHub) |
| `notebooks/01_data_preparation.ipynb` | `dbtRunner().invoke(["build", ...])` to run dbt from Python | [Programmatic invocations](https://docs.getdbt.com/reference/programmatic-invocations) | dbt Docs (dbt Labs) |
| `src/pipeline/forecast_demand.py` | `ExponentialSmoothing(trend="add", damped_trend=True, seasonal="add", seasonal_periods=7)` | [ExponentialSmoothing](https://www.statsmodels.org/stable/generated/statsmodels.tsa.holtwinters.ExponentialSmoothing.html) | statsmodels docs |
| `src/pipeline/forecast_demand.py` | `LGBMRegressor(objective="tweedie", n_estimators, learning_rate, min_child_samples)` | [LGBMRegressor](https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.LGBMRegressor.html) · [Parameters](https://lightgbm.readthedocs.io/en/stable/Parameters.html) | LightGBM docs |
| `src/pipeline/check_forecast_accuracy.py` | `IsolationForest(contamination=0.02).fit_predict()` | [IsolationForest](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html) | scikit-learn docs |
| `src/pipeline/check_inventory_health.py` | `NormalDist().inv_cdf(0.95)` for the z-score | [statistics.NormalDist](https://docs.python.org/3/library/statistics.html#statistics.NormalDist) | Python docs |
| `src/pipeline/check_inventory_health.py` | `cumsum`, `groupby`, `pd.cut` for age bands | [pandas user guide](https://pandas.pydata.org/docs/user_guide/index.html) | pandas docs |
| `src/pipeline/*.py` | `logging` with one timed line per message, read in the Airflow task logs | [Logging HOWTO](https://docs.python.org/3/howto/logging.html) | Python docs |
| `dbt/dbt_project.yml` | `model-paths`, `test-paths`, `+materialized: view` / `table` | [dbt_project.yml](https://docs.getdbt.com/reference/dbt_project.yml) | dbt Docs (dbt Labs) |
| `dbt/profiles.yml` | `type: sqlserver`, server, port, `encrypt`, `trust_cert` | [Microsoft SQL Server setup](https://docs.getdbt.com/docs/core/connect-data-platform/mssql-setup) | dbt Docs (dbt Labs) |
| `dbt/profiles.yml` | `{{ env_var('MSSQL_HOST', 'localhost') }}`, `{{ env_var('MSSQL_SA_PASSWORD') }}` | [env_var](https://docs.getdbt.com/reference/dbt-jinja-functions/env_var) | dbt Docs (dbt Labs) |
| `dbt/profiles.yml` | `backend: mssql-python` (no ODBC driver needed) | [dbt-sqlserver](https://github.com/dbt-msft/dbt-sqlserver) · [mssql-python](https://github.com/microsoft/mssql-python) | dbt-msft (GitHub) · Microsoft (GitHub) |
| `dbt/models/staging/sap/_sap__sources.yml` | `sources:` for MARA, MARC, VBAP, MSEG, dim_date; `{{ source() }}` in staging | [Add sources to your DAG](https://docs.getdbt.com/docs/build/sources) | dbt Docs (dbt Labs) |
| `dbt/models/staging/sap/stg_sap__*.sql` · `dbt/models/marts/*.sql` | `staging/` and `marts/` folders, `stg_sap__`, `fct_` and `dim_` names | [How we structure our dbt projects](https://docs.getdbt.com/best-practices/how-we-structure/1-guide-overview) | dbt Docs (dbt Labs) |
| `dbt/models/marts/*.sql` | `{{ ref() }}` to build on the staging models | [ref](https://docs.getdbt.com/reference/dbt-jinja-functions/ref) | dbt Docs (dbt Labs) |
| `_sap__models.yml` · `_marts__models.yml` | `data_tests:` `unique`, `not_null`, `accepted_values`, `relationships` with `arguments:` | [Add data tests to your DAG](https://docs.getdbt.com/docs/build/data-tests) · [data_tests](https://docs.getdbt.com/reference/resource-properties/data-tests) | dbt Docs (dbt Labs) |
| `dbt/tests/*.sql` | Singular tests: a query that returns the failing rows | [Add data tests to your DAG](https://docs.getdbt.com/docs/build/data-tests) | dbt Docs (dbt Labs) |
| `src/run_pipeline.py` | `subprocess.run(..., check=True)` to stop if a step fails | [subprocess.run](https://docs.python.org/3/library/subprocess.html#subprocess.run) | Python docs |
| `dags/fmcg_planning_pipeline.py` | Install with the constraints file, `airflow standalone` | [Quick Start](https://airflow.apache.org/docs/apache-airflow/stable/start.html) | Apache Airflow docs |
| `dags/fmcg_planning_pipeline.py` | `DAG(schedule=..., start_date=..., catchup=False)`, `BashOperator`, `>>` for task order | [Example BashOperator DAG](https://airflow.apache.org/docs/apache-airflow-providers-standard/stable/_modules/airflow/providers/standard/example_dags/example_bash_operator.html) | Apache Airflow docs |
| `src/build_excel.py` | `FormulaRule` in `ws.conditional_formatting.add()` | [Conditional formatting](https://openpyxl.readthedocs.io/en/3.1/formatting.html) | openpyxl docs |
| `src/build_excel.py` | `DataValidation(type="list")` and `add_data_validation()` for the drop-down | [Validating cells](https://openpyxl.readthedocs.io/en/3.1/validation.html) | openpyxl docs |
| `src/ai_assistant.py` | `anthropic.Anthropic().messages.create(model, max_tokens, system, messages)`, `reply.usage` | [Python SDK](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python) | Anthropic (Claude Docs) |
| `src/ai_assistant.py` | `load_dotenv()` for `ANTHROPIC_API_KEY` and `AI_MODEL` | [python-dotenv](https://github.com/theskumar/python-dotenv) | python-dotenv (GitHub) |
| `app.py` | `st.set_page_config`, `st.tabs`, `st.columns`, `st.selectbox`, `st.plotly_chart`, `st.dataframe`, `st.download_button`, `st.error`, `st.stop` | [API reference](https://docs.streamlit.io/develop/api-reference) | Streamlit Docs |
| `app.py` | `go.Figure`, `go.Bar` with `texttemplate`, `go.Heatmap` | [Graph objects](https://plotly.com/python/graph-objects/) · [Heatmap](https://plotly.com/python-api-reference/generated/plotly.graph_objects.Heatmap.html) | Plotly docs |
| `docs/diagrams/architecture.drawio` | Containers, orthogonal connectors, PNG export with the diagram embedded | [draw.io documentation](https://www.drawio.com/doc/) | draw.io |
| `docs/dbt/index.html` | `dbt docs generate --static` | [dbt docs commands](https://docs.getdbt.com/reference/commands/cmd-docs) | dbt Docs (dbt Labs) |
| `LICENSE` | MIT licence text | [MIT License](https://choosealicense.com/licenses/mit/) | choosealicense.com (GitHub) |
| `data/README.md` | Where the raw data comes from and how to download it | [SupplyGraph](https://github.com/ciol-researchlab/SupplyGraph) | Wasi, Islam & Akib (2024) |

</details>

Data: Wasi, Islam & Akib (2024), *SupplyGraph*, arXiv:2401.15299, [github.com/ciol-researchlab/SupplyGraph](https://github.com/ciol-researchlab/SupplyGraph)