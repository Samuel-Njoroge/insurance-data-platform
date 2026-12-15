"""Raw tables, loaded by dlt from CSV files in a folder or a bucket."""

import dagster as dg
from dagster_dlt import DagsterDltResource, DagsterDltTranslator, dlt_assets
from dagster_dlt.translator import DltResourceTranslatorData
from pydantic import Field

from coverflow.partitions import monthly_updates
from coverflow.project import REFERENCE_TABLES, TRANSACTION_TABLES, dlt_pipeline
from coverflow.resources.source_files_resource import SourceFilesResource


class RawTableTranslator(DagsterDltTranslator):
    def get_asset_spec(self, data: DltResourceTranslatorData) -> dg.AssetSpec:
        table = data.resource.name
        return super().get_asset_spec(data).replace_attributes(
            # Matches the key dagster-dbt gives the dbt source, which links the two.
            key=dg.AssetKey(["raw", table]),
            deps=[dg.AssetKey(["source_files", table.removeprefix("raw_")])],
        )


def source_for(tables: list[str], location: str | None = None, window=None):
    location = location or dlt_pipeline.default_source_files()
    return dlt_pipeline.csv_source(location, window).with_resources(*(f"raw_{table}" for table in tables))


@dlt_assets(
    dlt_source=source_for(REFERENCE_TABLES),
    dlt_pipeline=dlt_pipeline.build_pipeline(),
    name="load_reference_tables",
    group_name="raw_reference",
    dagster_dlt_translator=RawTableTranslator(),
)
def reference_tables(context: dg.AssetExecutionContext, dlt: DagsterDltResource, source_files: SourceFilesResource):
    """Small tables, replaced in full on every run."""
    yield from dlt.run(context=context, dlt_source=source_for(REFERENCE_TABLES, source_files.location))


class TransactionLoadConfig(dg.Config):
    full_refresh: bool = Field(
        default=False,
        description="Empty the tables before loading, which also removes deleted rows. Needs every partition selected.",
    )


@dlt_assets(
    dlt_source=source_for(TRANSACTION_TABLES),
    dlt_pipeline=dlt_pipeline.build_pipeline(),
    name="load_transaction_tables",
    group_name="raw_transactions",
    partitions_def=monthly_updates,
    backfill_policy=dg.BackfillPolicy.single_run(),
    dagster_dlt_translator=RawTableTranslator(),
)
def transaction_tables(
    context: dg.AssetExecutionContext,
    config: TransactionLoadConfig,
    dlt: DagsterDltResource,
    source_files: SourceFilesResource,
):
    """Tables that keep changing, merged by primary key for the months selected."""
    selected = context.partition_key_range
    if config.full_refresh and (selected.start, selected.end) != (
        monthly_updates.get_first_partition_key(),
        monthly_updates.get_last_partition_key(),
    ):
        raise dg.Failure("full_refresh empties the tables first, so it needs every partition selected.")

    window = context.partition_time_window
    yield from dlt.run(
        context=context,
        dlt_source=source_for(TRANSACTION_TABLES, source_files.location, (window.start, window.end)),
        refresh="drop_data" if config.full_refresh else None,
    )
