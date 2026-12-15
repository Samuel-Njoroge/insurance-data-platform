# Data Ingestion

[dlt](https://dlthub.com/docs) loads the source-system CSV files from
`ingestion/data/raw` into the `raw` schema of `dbt/coverhouse/dev.duckdb`.
Each file becomes one table: `claims.csv` loads into `raw.raw_claims`.

The files can also be read from S3-compatible storage, such as the local RustFS
service: see [storage/README.md](../storage/README.md).

## Load the data

From the repository root, with the virtual environment active:

```bash
python dlt/pipeline.py
```

Then build the models from `dbt/coverhouse` with `dbt build`. Dagster can run both
steps for you: see [dagster/README.md](../dagster/README.md). DuckDB allows one
writer at a time, so close other programs that have `dev.duckdb` open first.

## Full or incremental

Each table in `TABLES` in `pipeline.py` has its own load setting. `full` is the default.
Policies, policy endorsements, claims, claim settlements and payments are `incremental`:

```python
"branches": Table("branch_id"),
"claims": Table("claim_id", load="incremental"),
```

| Setting | What it does | Use when |
|---|---|---|
| `full` | Replaces the table with the contents of its file | The table is small, or the file is the only record of deleted rows |
| `incremental` | Merges rows by primary key if their `updated_at` is at or after the latest one already loaded | The table is large and every change sets a newer `updated_at` |

Incremental tables skip rows with an older `updated_at` and never delete rows.
They also need a `raw_staging` schema, which dlt creates for merging.

`generate_data.py` writes complete files with backdated `updated_at` values, so
reload everything after regenerating the files:

```bash
python dlt/pipeline.py --full-refresh
```

## Column types

Types are set in `pipeline.py`. Columns not listed there load as text. A value
that doesn't fit its type fails the load and leaves the existing tables as they were.

To add a table, put its CSV file in `ingestion/data/raw`, or in the bucket, and add
its name and primary key to `TABLES`.

## Inspect a load

Run these from the repository root, after at least one load:

```bash
dlt pipeline ingest_data info   # summary in the terminal
dlt pipeline ingest_data show   # dashboard in the browser
```

`.dlt/secrets.toml` points these commands at `dev.duckdb`. The dashboard needs
extra packages:

```bash
pip install "dlt[hub]" marimo pyarrow "ibis-framework[duckdb]"
```

dlt also adds `_dlt_` columns and tables to the `raw` schema to track loads.

Don't add an `__init__.py` to this folder. It would hide the installed `dlt` package.
