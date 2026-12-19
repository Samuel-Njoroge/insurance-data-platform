import sqlite3

import dagster as dg

from coverflow.defs.monitoring.sensors import record_monitoring, summarize_error
from coverflow.resources.monitoring_resource import MonitoringStore


@dg.asset(key=["raw", "raw_claims"])
def raw_claims():
    return dg.MaterializeResult(metadata={"rows_loaded": 180})


@dg.asset_check(asset=raw_claims)
def rows_match_source_file():
    return dg.AssetCheckResult(passed=False, severity=dg.AssetCheckSeverity.WARN)


@dg.asset(key=["staging", "stg_claims"], deps=[raw_claims])
def stg_claims():
    raise RuntimeError("Catalog Error: Table with name raw_claims does not exist!")


def run_and_record(instance, store):
    dg.materialize([raw_claims, rows_match_source_file], instance=instance)
    dg.materialize([stg_claims], instance=instance, raise_on_error=False)
    return record_monitoring(dg.build_sensor_context(instance=instance), monitoring=store)


def test_runs_checks_and_loads_are_recorded(tmp_path):
    store = MonitoringStore(path=str(tmp_path / "monitoring.db"))
    with dg.instance_for_test() as instance:
        result = run_and_record(instance, store)

    assert "Recorded 2 runs" in result.skip_message
    db = sqlite3.connect(tmp_path / "monitoring.db")
    runs = db.execute("SELECT status, failed_step, error FROM runs ORDER BY started_at").fetchall()
    assert [status for status, _, _ in runs] == ["SUCCESS", "FAILURE"]
    assert runs[1][1] == "staging__stg_claims"
    assert "raw_claims does not exist" in runs[1][2]
    assert db.execute("SELECT asset_key, check_name, passed, severity FROM check_results").fetchall() == [
        ("raw/raw_claims", "rows_match_source_file", 0, "WARN")
    ]
    assert db.execute("SELECT asset_key, layer, rows_loaded FROM loads").fetchall() == [("raw/raw_claims", "raw", 180)]
    assert db.execute("SELECT COUNT(*) FROM heartbeat").fetchone() == (1,)


def test_recording_again_adds_no_duplicates(tmp_path):
    store = MonitoringStore(path=str(tmp_path / "monitoring.db"))
    with dg.instance_for_test() as instance:
        first = run_and_record(instance, store)
        record_monitoring(dg.build_sensor_context(instance=instance, cursor=first.cursor if hasattr(first, "cursor") else None), monitoring=store)
        record_monitoring(dg.build_sensor_context(instance=instance), monitoring=store)

    db = sqlite3.connect(tmp_path / "monitoring.db")
    assert db.execute("SELECT COUNT(*) FROM runs").fetchone() == (2,)
    assert db.execute("SELECT COUNT(*) FROM check_results").fetchone() == (1,)
    assert db.execute("SELECT COUNT(*) FROM loads").fetchone() == (1,)


def test_dbt_failures_are_summarized_to_their_errors():
    message = (
        "dagster_dbt.errors.DagsterDbtCliRuntimeError: The dbt CLI process with command\n\n"
        "`dbt build --select a b c` failed.\n"
        "[error] [DbDriverFailed (dbt1308)]: Database Error in model stg_claims (target/run/stg_claims.sql)\n"
        "  Catalog Error: Table with name raw_claims does not exist!\n"
        "  LINE 29: FROM raw.raw_claims\n"
    )
    assert summarize_error(message) == (
        "Database Error in model stg_claims: Catalog Error: Table with name raw_claims does not exist!"
    )
