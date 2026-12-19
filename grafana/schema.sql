-- Pipeline history that Grafana reads. Dagster's record_monitoring sensor writes it.
-- Times are Unix seconds (UTC).

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    job_name TEXT NOT NULL,
    status TEXT NOT NULL,          -- QUEUED, STARTING, STARTED, SUCCESS, FAILURE, CANCELED
    started_at REAL,
    ended_at REAL,
    duration_seconds REAL,
    partitions TEXT,               -- the partition or range the run loaded, if any
    failed_step TEXT,
    error TEXT,                    -- the first lines of the failure
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_by_job ON runs (job_name, started_at);

CREATE TABLE IF NOT EXISTS check_results (
    event_id INTEGER PRIMARY KEY,  -- Dagster's event storage id
    run_id TEXT NOT NULL,
    asset_key TEXT NOT NULL,       -- such as raw/raw_claims or mart/fct_sales
    check_name TEXT NOT NULL,      -- dbt tests appear here as well as Dagster checks
    passed INTEGER NOT NULL,
    severity TEXT NOT NULL,        -- ERROR stops the run, WARN doesn't
    evaluated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS checks_by_key ON check_results (asset_key, check_name, event_id);

CREATE TABLE IF NOT EXISTS loads (
    event_id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    asset_key TEXT NOT NULL,
    layer TEXT NOT NULL,           -- raw, staging, intermediate, mart or superset
    materialized_at REAL NOT NULL,
    rows_loaded INTEGER            -- known for raw tables, which dlt loads
);
CREATE INDEX IF NOT EXISTS loads_by_asset ON loads (asset_key, materialized_at);

-- One row, updated on every tick, so Grafana can tell that Dagster is running.
CREATE TABLE IF NOT EXISTS heartbeat (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    recorded_at REAL NOT NULL
);
