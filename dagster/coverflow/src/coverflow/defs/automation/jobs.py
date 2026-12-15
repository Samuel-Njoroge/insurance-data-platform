"""One job per layer, plus one for each kind of raw load.

Each layer's job starts when the layer before it succeeds: see sensors.py.
"""

import dagster as dg

ingest_reference = dg.define_asset_job(
    "ingest_reference",
    selection=dg.AssetSelection.groups("raw_reference"),
    description="Reload agents, branches, customers and the other small tables.",
)
ingest_transactions = dg.define_asset_job(
    "ingest_transactions",
    selection=dg.AssetSelection.groups("raw_transactions"),
    description="Load policies, claims, payments and related changes for the months selected.",
)
build_staging = dg.define_asset_job(
    "build_staging",
    selection=dg.AssetSelection.groups("staging"),
    description="Build and test the staging models. Starts after the raw tables load.",
)
build_intermediate = dg.define_asset_job(
    "build_intermediate",
    selection=dg.AssetSelection.groups("intermediate"),
    description="Build and test the intermediate models. Starts after build_staging.",
)
build_marts = dg.define_asset_job(
    "build_marts",
    selection=dg.AssetSelection.groups("mart_dimensions", "mart_facts"),
    description="Build and test the dimensions and facts. Starts after build_intermediate.",
)
publish_marts = dg.define_asset_job(
    "publish_marts",
    selection=dg.AssetSelection.groups("publish"),
    description="Copy the marts to the file Superset reads. Starts after build_marts.",
)
