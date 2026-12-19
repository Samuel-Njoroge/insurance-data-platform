"""Record runs, check results and loads in the SQLite file that Grafana reads.

The sensor is on by default. It only reads Dagster's own history, so it never starts a run.
"""

import json
import re
import time
from datetime import datetime, timezone

import dagster as dg

from coverflow.resources.monitoring_resource import MonitoringStore

FINISHED = {dg.DagsterRunStatus.SUCCESS, dg.DagsterRunStatus.FAILURE, dg.DagsterRunStatus.CANCELED}
RUNS_PER_TICK = 100
ERROR_LENGTH = 600
KEEP_DAYS = 180
# Run timestamps can tie, so each tick looks back a little and records idempotently.
OVERLAP_SECONDS = 1.0


def partitions_of(run: dg.DagsterRun) -> str | None:
    tags = run.tags
    if "dagster/partition" in tags:
        return tags["dagster/partition"]
    start, end = tags.get("dagster/asset_partition_range_start"), tags.get("dagster/asset_partition_range_end")
    return f"{start}...{end}" if start else None


def summarize_error(message: str) -> str:
    """The reason for a failure, short enough for an alert.

    A dbt failure's message starts with the whole dbt command. Its useful part is the
    `[error]` lines at the end, which name the model or test and the database error.
    """
    lines = [line.strip() for line in message.splitlines() if line.strip()]
    reasons = []
    for index, line in enumerate(lines):
        if line.startswith("[error]"):
            reason = re.sub(r"^\[error\]\s*(\[[^\]]*\]:\s*)?", "", line)
            reason = re.sub(r"\s*\(target/.*?\)$", "", reason)
            detail = lines[index + 1] if index + 1 < len(lines) and not lines[index + 1].startswith("[") else ""
            reasons.append(f"{reason}: {detail}" if detail else reason)
    text = "\n".join(reasons) if reasons else "\n".join(lines[:3])
    return text[:ERROR_LENGTH]


def root_cause(error):
    """Dagster wraps a step's exception in its own error; the cause is the one to report."""
    while error.cause is not None:
        error = error.cause
    return error


def run_events(instance: dg.DagsterInstance, run_id: str):
    """Yield the run's loads, check results and step failures."""
    wanted = {
        dg.DagsterEventType.ASSET_MATERIALIZATION,
        dg.DagsterEventType.ASSET_CHECK_EVALUATION,
        dg.DagsterEventType.STEP_FAILURE,
    }
    cursor = None
    while True:
        page = instance.get_records_for_run(run_id, cursor=cursor, of_type=wanted, limit=1000)
        yield from page.records
        if not page.has_more:
            return
        cursor = page.cursor


def record_run(connection, instance: dg.DagsterInstance, record: dg.RunRecord) -> dict[str, int]:
    run = record.dagster_run
    counts = {"checks": 0, "loads": 0}
    failed_step = error = None

    if run.status in FINISHED:
        for event_record in run_events(instance, run.run_id):
            entry = event_record.event_log_entry
            event = entry.dagster_event
            data = event.event_specific_data
            if event.event_type == dg.DagsterEventType.ASSET_MATERIALIZATION:
                key = data.materialization.asset_key
                rows = data.materialization.metadata.get("rows_loaded")
                connection.execute(
                    "INSERT OR IGNORE INTO loads VALUES (?, ?, ?, ?, ?, ?)",
                    (event_record.storage_id, run.run_id, key.to_user_string(), key.path[0], entry.timestamp,
                     int(rows.value) if rows is not None else None),
                )
                counts["loads"] += 1
            elif event.event_type == dg.DagsterEventType.ASSET_CHECK_EVALUATION:
                connection.execute(
                    "INSERT OR IGNORE INTO check_results VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (event_record.storage_id, run.run_id, data.asset_key.to_user_string(), data.check_name,
                     int(data.passed), data.severity.value, entry.timestamp),
                )
                counts["checks"] += 1
            elif event.event_type == dg.DagsterEventType.STEP_FAILURE and failed_step is None:
                failed_step = event.step_key
                error = summarize_error(root_cause(data.error).message) if data.error else entry.user_message

    started, ended = record.start_time, record.end_time
    connection.execute(
        """
        INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (run_id) DO UPDATE SET
            status = excluded.status, started_at = excluded.started_at, ended_at = excluded.ended_at,
            duration_seconds = excluded.duration_seconds, failed_step = excluded.failed_step,
            error = excluded.error, updated_at = excluded.updated_at
        """,
        (run.run_id, run.job_name, run.status.value, started, ended,
         ended - started if started and ended else None, partitions_of(run), failed_step, error,
         record.update_timestamp.timestamp()),
    )
    return counts


@dg.sensor(minimum_interval_seconds=30, default_status=dg.DefaultSensorStatus.RUNNING)
def record_monitoring(context: dg.SensorEvaluationContext, monitoring: MonitoringStore):
    """Copy new and changed runs, with their checks and loads, to the monitoring file."""
    since = json.loads(context.cursor)["updated_after"] if context.cursor else 0.0
    records = context.instance.get_run_records(
        dg.RunsFilter(updated_after=datetime.fromtimestamp(max(since - OVERLAP_SECONDS, 0), tz=timezone.utc)),
        limit=RUNS_PER_TICK,
        order_by="update_timestamp",
        ascending=True,
    )

    totals = {"runs": 0, "checks": 0, "loads": 0}
    connection = monitoring.connect()
    try:
        with connection:
            for record in records:
                counts = record_run(connection, context.instance, record)
                totals["runs"] += 1
                totals["checks"] += counts["checks"]
                totals["loads"] += counts["loads"]
                since = max(since, record.update_timestamp.timestamp())
            now = time.time()
            connection.execute(
                "INSERT INTO heartbeat VALUES (1, ?) ON CONFLICT (id) DO UPDATE SET recorded_at = excluded.recorded_at",
                (now,),
            )
            cutoff = now - KEEP_DAYS * 86400
            connection.execute("DELETE FROM check_results WHERE evaluated_at < ?", (cutoff,))
            connection.execute("DELETE FROM loads WHERE materialized_at < ?", (cutoff,))
            connection.execute("DELETE FROM runs WHERE updated_at < ?", (cutoff,))
    finally:
        connection.close()

    context.update_cursor(json.dumps({"updated_after": since}))
    return dg.SkipReason(
        f"Recorded {totals['runs']} runs, {totals['checks']} check results and {totals['loads']} loads."
    )
