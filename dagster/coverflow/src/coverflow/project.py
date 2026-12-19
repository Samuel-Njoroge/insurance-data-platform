"""Paths to the rest of the repository, and the dlt pipeline that lives there."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[4]
DBT_PROJECT_DIR = REPO_ROOT / "dbt" / "coverhouse"
PUBLISHED_MARTS = REPO_ROOT / "superset" / "data" / "marts.duckdb"
MONITORING_DB = REPO_ROOT / "grafana" / "data" / "monitoring.db"
MONITORING_SCHEMA = REPO_ROOT / "grafana" / "schema.sql"


def _load_dlt_pipeline() -> ModuleType:
    # The repository's dlt/ folder can't be a package, because that would hide the
    # installed dlt library, so the module is loaded from its path.
    spec = importlib.util.spec_from_file_location("coverhouse_dlt_pipeline", REPO_ROOT / "dlt" / "pipeline.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dlt looks the module up by name
    spec.loader.exec_module(module)
    return module


dlt_pipeline = _load_dlt_pipeline()

REFERENCE_TABLES = [name for name, table in dlt_pipeline.TABLES.items() if table.load == "full"]
TRANSACTION_TABLES = [name for name, table in dlt_pipeline.TABLES.items() if table.load == "incremental"]
