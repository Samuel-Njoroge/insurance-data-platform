# Pipeline Monitoring

Grafana shows whether the pipeline is healthy and sends alerts when it isn't. Superset
stays the place for business dashboards; Grafana is for running the pipeline.

## Start

```bash
make up            # everything, Grafana included
grafana/start.sh   # Grafana on its own
```

Open http://localhost:3001 and sign in as `admin`. The password is
`GRAFANA_ADMIN_PASSWORD` in `grafana/.env`, which the first start creates. The
**Pipeline health** dashboard opens first.

The first start also downloads Grafana's SQLite plugin (about 80 MB), so it takes a
few minutes on a slow connection. Later starts reuse it.

Grafana saves the password the first time it starts. If you change it in
`grafana/.env` afterwards, reset Grafana (see the end of this page).

## Where the data comes from

Dagster's `record_monitoring` sensor runs every 30 seconds and copies its history into
`grafana/data/monitoring.db`, a SQLite file. Grafana only reads it.

| Table | One row per | Holds |
|---|---|---|
| `runs` | job run | job, status, start and end, duration, partitions, failing step and reason |
| `check_results` | check result | dbt tests and Dagster checks: table, check, passed, severity |
| `loads` | table materialized | table, layer, time, and for raw tables the rows dlt loaded |
| `heartbeat` | – | when the sensor last ran, which shows Dagster is up |

The schema is in `schema.sql`. History older than 180 days is deleted. The sensor is on
by default, and it never starts a run.

SQLite is used instead of DuckDB because Grafana can read it while Dagster writes, and
its Grafana plugin is signed.

## Dashboard

| Panel | Shows |
|---|---|
| Jobs failing now, Checks failing now | Counts; green at zero |
| Since the last raw load | Turns orange after 26 hours, red after 50 |
| Runs that succeeded | Share of finished runs in the time range |
| Latest run of each job, Recent failures | With the reason for each failure |
| Run duration by job, Rows loaded per raw table | Trends over time |
| Checks failing now, Check results by layer | Which tests and checks fail, and where |

The dashboard is provisioned from `dashboards/pipeline-health.json` and can't be edited
in Grafana. To change it, edit a copy in Grafana, export its JSON over that file, and
restart Grafana.

## Alerts

| Alert | Fires when | Default |
|---|---|---|
| A pipeline job failed | The latest run of a job failed. One alert per job. | On |
| A data check is failing | The latest result of a dbt test or Dagster check failed | On |
| A run has been going for over an hour | Usually a DuckDB lock, for example from DBeaver | On |
| Dagster has stopped recording | No heartbeat for over 15 minutes | On |
| Raw data hasn't loaded for over a day | No successful ingest for 26 hours | Paused |

Each alert resolves by itself when the job or check next succeeds. The rules are in
`provisioning/alerting/rules.yaml`. The stale-data alert is paused because loads are
started by hand; unpause it in Grafana, or set `isPaused: false`, once loads run on a
schedule.

Alerts show under **Alerting → Alert rules**. To get them in Slack:

1. Create an incoming webhook in Slack.
2. Put its URL in `grafana/.env`: `GRAFANA_SLACK_WEBHOOK_URL=https://hooks.slack.com/...`
3. Run `grafana/start.sh` again.

## Check the setup

```bash
python3 grafana/check.py
```

It checks the data source, the dashboard and the alert rules, and runs every panel's
and rule's query. CI runs it on every pull request.

## Stop or reset

```bash
docker compose -f grafana/compose.yaml --env-file grafana/.env stop     # stop, keep everything
docker compose -f grafana/compose.yaml --env-file grafana/.env down -v  # delete Grafana's settings
rm grafana/data/monitoring.db                                            # delete the history
```

After deleting the history, Dagster records new runs from then on; earlier runs aren't
copied again.
