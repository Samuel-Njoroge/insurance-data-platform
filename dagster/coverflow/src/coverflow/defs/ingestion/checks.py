import csv

import dagster as dg
from dagster_duckdb import DuckDBResource

from coverflow.project import dlt_pipeline
from coverflow.resources.source_files_resource import SourceFilesResource

CHECK_NAME = "rows_match_source_file"


@dg.multi_asset_check(
    specs=[
        dg.AssetCheckSpec(
            CHECK_NAME,
            asset=dg.AssetKey(["raw", f"raw_{table}"]),
            description="The table has as many rows as its CSV file. Warns if partitions are missing or rows were deleted.",
        )
        for table in dlt_pipeline.TABLES
    ],
    can_subset=True,
)
def raw_row_counts(
    context: dg.AssetCheckExecutionContext, duckdb: DuckDBResource, source_files: SourceFilesResource
):
    with duckdb.get_connection() as connection:
        for check_key in sorted(context.selected_asset_check_keys):
            schema, table = check_key.asset_key.path
            with source_files.file(table.removeprefix("raw_")).open(newline="", encoding="utf-8") as csv_file:
                expected = sum(1 for _ in csv.DictReader(csv_file))
            actual = connection.execute(f"SELECT COUNT(*) FROM {schema}.{table}").fetchone()[0]
            yield dg.AssetCheckResult(
                check_name=CHECK_NAME,
                asset_key=check_key.asset_key,
                passed=actual == expected,
                severity=dg.AssetCheckSeverity.WARN,
                metadata={"rows_in_table": actual, "rows_in_file": expected},
            )
