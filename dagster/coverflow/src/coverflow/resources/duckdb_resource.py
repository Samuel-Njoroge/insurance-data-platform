from dagster_duckdb import DuckDBResource

from coverflow.project import dlt_pipeline

duckdb_resource = DuckDBResource(database=str(dlt_pipeline.DEFAULT_DATABASE))
