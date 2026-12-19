# Data Platform Orchestration

Dagster loads the CSV files with dlt, builds and tests the dbt models, then publishes
the marts to Superset. Every table appears in its UI, from source file to mart.

## Start

Install once, from the repository root:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Then start Dagster and open http://localhost:3000:

```bash
dagster/start.sh
```

The script uses the repository's `venv` and settings, so there is nothing to
activate or export. DuckDB allows one writer at a time, so disconnect other
programs, such as DBeaver, from `dev.duckdb` first.

## First load

1. Under **Jobs**, run `ingest_reference`.
2. Run `ingest_transactions` and select all partitions.

The staging, intermediate, mart and publish jobs then run by themselves, in that order.

## Jobs

There is one job per layer. Each starts when the one before it succeeds, so every
model is built once per load, and a failed load or test stops the layers after it.

| Job | Builds | Starts |
|---|---|---|
| `ingest_reference` | The small raw tables: agents, beneficiaries, branches, customers, products | By hand, by schedule or when files change |
| `ingest_transactions` | Raw policies, endorsements, claims, settlements and payments, for the months selected | By hand, by schedule or when files change |
| `build_staging` | All staging models | After a raw load |
| `build_intermediate` | All intermediate models | After `build_staging` |
| `build_marts` | All dimensions and facts | After `build_intermediate` |
| `publish_marts` | The copy of the marts that Superset reads | After `build_marts` |

When both raw loads run together, staging waits for the second one. Running assets
from the asset graph instead of from a job doesn't start the next layer.

## Automation

| Name | Type | Default | What it does |
|---|---|---|---|
| `source_files_changed` | Sensor | Off | Reloads the tables whose CSV files changed, in the folder or the bucket |
| `daily_reference_load` | Schedule | Off | Runs `ingest_reference` at 06:00 Nairobi time |
| `daily_transactions_load` | Schedule | Off | Loads this month and last month at 06:00 Nairobi time |
| `build_staging_after_ingest` | Sensor | On | Starts `build_staging` |
| `build_intermediate_after_build_staging` | Sensor | On | Starts `build_intermediate` |
| `build_marts_after_build_intermediate` | Sensor | On | Starts `build_marts` |
| `publish_marts_after_build_marts` | Sensor | On | Starts `publish_marts` |
| `record_monitoring` | Sensor | On | Copies runs, check results and loads to `grafana/data/monitoring.db` every 30 seconds, for Grafana. Never starts a run |

For hands-off updates, turn on `source_files_changed`. The schedules are for
sources that don't arrive as files. Automation only runs while Dagster is running.

## Partitions

Transaction tables are split by the month of `updated_at`, from August 2023. A
table is partitioned when its load setting in `dlt/pipeline.py` is `incremental`.
To reload some months, select them when you run `ingest_transactions`.

Loading a month adds and updates rows but doesn't delete any. To remove rows that
are no longer in the files, run `ingest_transactions` for every partition with
`full_refresh: true`. The dbt jobs that follow do a full refresh too. The
`source_files_changed` sensor does this whenever a transaction file changes.

## Where things are

| Path in `coverflow/src/coverflow` | Contents |
|---|---|
| `defs/ingestion` | Raw table assets and row count checks |
| `defs/transformation` | dbt assets |
| `defs/publishing` | The copy of the marts for Superset |
| `defs/monitoring` | The sensor that records pipeline history for Grafana |
| `defs/automation` | Jobs, schedules and sensors |
| `resources` | dbt, DuckDB, source file and monitoring file connections |

Run the tests from `dagster/coverflow` with `pytest`.
