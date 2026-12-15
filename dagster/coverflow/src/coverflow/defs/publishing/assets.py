"""The copy of the marts that Superset reads."""

import os

import dagster as dg
import duckdb

from coverflow.defs.transformation.assets import dbt_models
from coverflow.project import PUBLISHED_MARTS, dlt_pipeline

# Dashboards don't need these, so they never leave the warehouse.
PERSONAL_COLUMNS = {"national_id", "email", "phone_number", "date_of_birth"}


@dg.asset(
    key=["superset", "marts"],
    group_name="publish",
    kinds={"duckdb"},
    deps=sorted(key for key in dbt_models.keys if key.path[0] == "mart"),
)
def published_marts(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    """A separate DuckDB file with every mart table, without personal details.

    DuckDB locks a file while writing to it, so dashboards can't share the warehouse
    file with the pipeline. The new file replaces the old one in a single step, so
    dashboards always see a complete copy.
    """
    PUBLISHED_MARTS.parent.mkdir(parents=True, exist_ok=True)
    building = PUBLISHED_MARTS.with_suffix(".building")
    building.unlink(missing_ok=True)

    row_counts = {}
    with duckdb.connect(str(building)) as connection:
        connection.execute(f"ATTACH '{dlt_pipeline.DEFAULT_DATABASE}' AS warehouse (READ_ONLY)")
        connection.execute("CREATE SCHEMA mart")
        columns = connection.execute(
            "SELECT table_name, list(column_name ORDER BY column_index) FROM duckdb_columns()"
            " WHERE database_name = 'warehouse' AND schema_name = 'mart' GROUP BY table_name ORDER BY table_name"
        ).fetchall()
        for table, names in columns:
            kept = ", ".join(name for name in names if name not in PERSONAL_COLUMNS)
            connection.execute(f"CREATE TABLE mart.{table} AS SELECT {kept} FROM warehouse.mart.{table}")
            row_counts[table] = connection.execute(f"SELECT COUNT(*) FROM mart.{table}").fetchone()[0]
        connection.execute("DETACH warehouse")

    if not row_counts:
        raise dg.Failure("The warehouse has no mart tables to publish.")
    os.replace(building, PUBLISHED_MARTS)
    return dg.MaterializeResult(metadata={"path": dg.MetadataValue.path(PUBLISHED_MARTS), **row_counts})
