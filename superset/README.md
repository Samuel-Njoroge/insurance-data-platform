# Data Visualization

Superset shows the mart tables in an **Executive overview** dashboard: written
premium, incurred claims, loss ratio and active policies, by month, branch and
product.

## Start

1. In Dagster, run the `publish_marts` job. It also runs by itself after every load.
2. Start Superset. The first start installs it, which can take several minutes:

   ```bash
   superset/start.sh
   ```

3. Open http://localhost:8088 and sign in as `admin`. The password is in
   `superset/.env`, which is created on the first start.

Superset has its own environment in `superset/.venv`, because its packages conflict
with the ones in the root `venv`. The script uses it for you.

## Where the data comes from

Superset reads `superset/data/marts.duckdb`, a read-only copy of the `mart` schema.
DuckDB allows one writer at a time, so a separate copy lets the dashboards stay open
while Dagster loads data. Each publish replaces the copy, and no restart is needed.

The copy leaves out national IDs, email addresses, phone numbers and dates of birth.
Customer, agent and beneficiary names are still included. The list of columns is in
`dagster/coverflow/src/coverflow/defs/publishing/assets.py`.

## Change a dashboard

Edit it in Superset, then save it to `superset/assets` and commit the result:

```bash
superset/save.sh
```

Dashboards are loaded from `assets` only on the first start, so restarting never
overwrites your edits. To go back to the saved version, stop Superset, delete
`superset/data/superset.db` and `superset/data/.ready`, and start it again. This
removes everything in Superset that isn't in `assets`, including other users.

## Limits

This setup is for one machine: it only accepts connections from this computer and
keeps its settings in SQLite. To share it with a team, use PostgreSQL for the settings
and put it behind HTTPS.
