"""Staging, intermediate and mart models, built by dbt."""

import json
from collections.abc import Mapping
from typing import Any

import dagster as dg
from dagster_dbt import DagsterDbtTranslator, DbtCliResource, dbt_assets
from pydantic import Field

from coverflow.resources.dbt_resource import dbt_project


class CoverhouseDbtTranslator(DagsterDbtTranslator):
    def get_group_name(self, dbt_resource_props: Mapping[str, Any]) -> str | None:
        # The folder path: staging, intermediate, mart_dimensions or mart_facts.
        return "_".join(dbt_resource_props["fqn"][1:-1])


def tests_of_other_models(context: dg.AssetExecutionContext) -> list[str]:
    """Names of the tests that don't belong to the models in this run.

    dbt runs every test that touches a selected model. In a run of some models, that
    includes tests of models it isn't building, which may be out of date or not exist.
    """
    manifest = json.loads(dbt_project.manifest_path.read_text())
    selected = {
        unique_id
        for unique_id, node in manifest["nodes"].items()
        if node["resource_type"] == "model"
        and dg.AssetKey([node["schema"], node["name"]]) in context.selected_asset_keys
    }
    return [
        node["name"]
        for node in manifest["nodes"].values()
        if node["resource_type"] == "test"
        # A test file in tests/ has no model of its own, so it needs all the models it reads.
        and not selected.issuperset([node["attached_node"]] if node.get("attached_node") else node["depends_on"]["nodes"])
    ]


class DbtBuildConfig(dg.Config):
    full_refresh: bool = Field(
        default=False, description="Rebuild incremental models from scratch, which also removes deleted rows."
    )


@dbt_assets(
    manifest=dbt_project.manifest_path,
    project=dbt_project,
    name="dbt_build",
    dagster_dbt_translator=CoverhouseDbtTranslator(),
)
def dbt_models(context: dg.AssetExecutionContext, config: DbtBuildConfig, dbt: DbtCliResource):
    args = ["build"]
    if config.full_refresh:
        args.append("--full-refresh")
    if excluded := tests_of_other_models(context):
        args += ["--exclude", " ".join(excluded)]
    yield from dbt.cli(args, context=context).stream()
