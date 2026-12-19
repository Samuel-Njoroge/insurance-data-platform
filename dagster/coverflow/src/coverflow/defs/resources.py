import dagster as dg
from dagster_dlt import DagsterDltResource

from coverflow.resources.dbt_resource import dbt_resource
from coverflow.resources.duckdb_resource import duckdb_resource
from coverflow.resources.monitoring_resource import monitoring_store
from coverflow.resources.source_files_resource import source_files_resource


@dg.definitions
def resources() -> dg.Definitions:
    return dg.Definitions(
        resources={
            "dbt": dbt_resource,
            "dlt": DagsterDltResource(),
            "duckdb": duckdb_resource,
            "monitoring": monitoring_store,
            "source_files": source_files_resource,
        },
        # DuckDB allows one writing process, so steps in a run go one at a time.
        # deployment/dagster.yaml does the same for runs.
        executor=dg.in_process_executor,
    )
