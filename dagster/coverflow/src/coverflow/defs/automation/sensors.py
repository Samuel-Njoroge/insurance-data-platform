"""Event-driven runs.

source_files_changed starts switched off; turn it on in the UI. The sensors that start
each layer after the one before are on by default.
"""

import json
import time

import dagster as dg

from coverflow.defs.automation.jobs import (
    build_intermediate,
    build_marts,
    build_staging,
    ingest_reference,
    ingest_transactions,
    publish_marts,
)
from coverflow.partitions import monthly_updates, partition_range_tags
from coverflow.project import REFERENCE_TABLES, TRANSACTION_TABLES
from coverflow.resources.source_files_resource import SourceFilesResource

# Wait until files have been left alone this long, so a half-written file isn't loaded.
SETTLE_SECONDS = 30


@dg.sensor(jobs=[ingest_reference, ingest_transactions], minimum_interval_seconds=60)
def source_files_changed(context: dg.SensorEvaluationContext, source_files: SourceFilesResource):
    """Reload the tables whose CSV files changed.

    Each file is a complete extract, so changed transaction tables are reloaded for
    every month, which also removes rows that are no longer in the file.
    """
    tables = REFERENCE_TABLES + TRANSACTION_TABLES
    missing = [table for table in tables if not source_files.file(table).is_file()]
    if missing:
        return dg.SkipReason(f"Waiting for missing files: {', '.join(missing)}")

    stats = {table: source_files.file(table).stat() for table in tables}
    if time.time() - max(stat.st_mtime for stat in stats.values()) < SETTLE_SECONDS:
        return dg.SkipReason("Files changed moments ago; waiting for them to settle.")

    current = {table: [stat.st_mtime_ns, stat.st_size] for table, stat in stats.items()}
    previous = json.loads(context.cursor) if context.cursor else {}
    changed = {table for table in tables if current[table] != previous.get(table)}
    if not changed:
        return dg.SkipReason("No file has changed.")

    def keys(group: list[str]) -> list[dg.AssetKey]:
        return [dg.AssetKey(["raw", f"raw_{table}"]) for table in group if table in changed]

    requests = []
    if reference := keys(REFERENCE_TABLES):
        requests.append(dg.RunRequest(job_name=ingest_reference.name, asset_selection=reference))
    if transactions := keys(TRANSACTION_TABLES):
        requests.append(
            dg.RunRequest(
                job_name=ingest_transactions.name,
                asset_selection=transactions,
                run_config=full_refresh_config("load_transaction_tables"),
                tags=partition_range_tags(
                    monthly_updates.get_first_partition_key(), monthly_updates.get_last_partition_key()
                ),
            )
        )
    return dg.SensorResult(run_requests=requests, cursor=json.dumps(current))


def newest_run_records(instance: dg.DagsterInstance, job_name: str):
    return instance.get_run_records(dg.RunsFilter(job_name=job_name), limit=1)


def full_refresh_config(op_name: str) -> dict:
    return {"ops": {op_name: {"config": {"full_refresh": True}}}}


def was_full_refresh(run: dg.DagsterRun) -> bool:
    ops = run.run_config.get("ops", {})
    return any(op.get("config", {}).get("full_refresh", False) for op in ops.values())


def start_next_layer(after: list, job, runs_dbt: bool = True) -> dg.SensorDefinition:
    """Run a job each time one of the jobs before it succeeds."""

    @dg.run_status_sensor(
        name=f"{job.name}_after_{'ingest' if len(after) > 1 else after[0].name}",
        run_status=dg.DagsterRunStatus.SUCCESS,
        monitored_jobs=after,
        request_job=job,
        minimum_interval_seconds=10,
        default_status=dg.DefaultSensorStatus.RUNNING,
        description=f"Run {job.name} when {' or '.join(upstream.name for upstream in after)} succeeds.",
    )
    def start(context: dg.RunStatusSensorContext):
        # The two raw loads usually start together. Only the latest starts the next
        # layer, so it is built once, from complete data.
        runs = [run for upstream in after for run in newest_run_records(context.instance, upstream.name)]
        newest = max(runs, key=lambda record: record.create_timestamp).dagster_run
        if newest.run_id != context.dagster_run.run_id:
            return dg.SkipReason(f"Leaving it to the newer {newest.job_name} run.")

        not_loaded = [
            table
            for table in REFERENCE_TABLES + TRANSACTION_TABLES
            if context.instance.get_latest_materialization_event(dg.AssetKey(["raw", f"raw_{table}"])) is None
        ]
        if not_loaded:
            return dg.SkipReason(f"Waiting for the first load of: {', '.join(not_loaded)}")

        full_refresh = runs_dbt and was_full_refresh(context.dagster_run)
        return dg.RunRequest(run_config=full_refresh_config("dbt_build") if full_refresh else {})

    return start


build_staging_sensor = start_next_layer([ingest_reference, ingest_transactions], build_staging)
build_intermediate_sensor = start_next_layer([build_staging], build_intermediate)
build_marts_sensor = start_next_layer([build_intermediate], build_marts)
publish_marts_sensor = start_next_layer([build_marts], publish_marts, runs_dbt=False)
