import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import dagster as dg
import pytest

from coverflow.definitions import defs as load_defs
from coverflow.defs.automation.schedules import daily_transactions_load
from coverflow.defs.automation.sensors import source_files_changed
from coverflow.project import REFERENCE_TABLES, TRANSACTION_TABLES, dlt_pipeline
from coverflow.resources.source_files_resource import SourceFilesResource


@pytest.fixture(scope="module")
def graph():
    return load_defs().resolve_asset_graph()


def test_staging_models_depend_on_the_raw_tables(graph):
    for table in dlt_pipeline.TABLES:
        assert graph.get(dg.AssetKey(["staging", f"stg_{table}"])).parent_keys == {
            dg.AssetKey(["raw", f"raw_{table}"])
        }


def test_only_transaction_tables_are_partitioned(graph):
    for table in dlt_pipeline.TABLES:
        is_partitioned = graph.get(dg.AssetKey(["raw", f"raw_{table}"])).partitions_def is not None
        assert is_partitioned == (table in TRANSACTION_TABLES)


def test_each_dbt_model_is_in_exactly_one_layer_job(graph):
    definitions = load_defs()
    jobs = [definitions.resolve_job_def(name) for name in ("build_staging", "build_intermediate", "build_marts")]
    built = [key for job in jobs for key in job.asset_layer.selected_asset_keys]
    models = {key for key in graph.materializable_asset_keys if key.path[0] not in ("raw", "superset")}
    assert sorted(built) == sorted(models)


def test_daily_load_covers_last_month_too():
    first_of_march = datetime(2026, 3, 1, 6, tzinfo=ZoneInfo("Africa/Nairobi"))
    request = daily_transactions_load(dg.build_schedule_context(scheduled_execution_time=first_of_march))
    assert request.tags["dagster/asset_partition_range_start"] == "2026-02-01"
    assert request.tags["dagster/asset_partition_range_end"] == "2026-03-01"


def test_sensor_requests_only_changed_files(tmp_path):
    long_ago = time.time() - 600
    for table in REFERENCE_TABLES + TRANSACTION_TABLES:
        file = tmp_path / f"{table}.csv"
        file.write_text("id\n")
        os.utime(file, (long_ago, long_ago))
    files = SourceFilesResource(location=str(tmp_path))

    first = source_files_changed(dg.build_sensor_context(), source_files=files)
    assert [request.job_name for request in first.run_requests] == ["ingest_reference", "ingest_transactions"]

    os.utime(tmp_path / "claims.csv", (long_ago + 60, long_ago + 60))
    second = source_files_changed(dg.build_sensor_context(cursor=first.cursor), source_files=files)
    assert [request.asset_selection for request in second.run_requests] == [[dg.AssetKey(["raw", "raw_claims"])]]

    third = source_files_changed(dg.build_sensor_context(cursor=second.cursor), source_files=files)
    assert isinstance(third, dg.SkipReason)


def test_defining_the_source_reads_no_files(monkeypatch):
    # Dagster defines the source when it loads, so this must work while storage is down.
    monkeypatch.setenv("AWS_ENDPOINT_URL", "http://127.0.0.1:9")
    source = dlt_pipeline.csv_source("s3://unreachable-bucket/raw")
    assert sorted(source.resources) == sorted(f"raw_{table}" for table in dlt_pipeline.TABLES)


def test_source_files_report_present_files_and_changes(tmp_path):
    (tmp_path / "claims.csv").write_text("claim_id\n1\n")
    files = dlt_pipeline.SourceFiles(tmp_path)
    assert files.missing(["claims", "payments"]) == ["payments"]
    before = files.versions()["claims"]
    (tmp_path / "claims.csv").write_text("claim_id\n1\n2\n")
    assert files.versions()["claims"] != before
    with files.open("claims") as csv_file:
        assert csv_file.read() == "claim_id\n1\n2\n"
