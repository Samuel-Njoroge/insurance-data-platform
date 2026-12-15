"""Load the source-system CSV files into the DuckDB `raw` schema with dlt.

Do not add an `__init__.py` to this folder: it would hide the installed `dlt` package.
"""

import argparse
import csv
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Literal, NamedTuple

import dlt


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_DIR = REPO_ROOT / "ingestion" / "data" / "raw"
DEFAULT_DATABASE = REPO_ROOT / "dbt" / "coverhouse" / "dev.duckdb"


class Table(NamedTuple):
    primary_key: str
    # "full" replaces the table on every run, so the file must hold every row.
    # "incremental" merges only rows whose updated_at is at or after the latest
    # one already loaded. It never deletes rows.
    load: Literal["full", "incremental"] = "full"


# CSV file name -> how to load it. Each file loads into raw.raw_<name>.
# Dagster loads the incremental tables in monthly partitions of updated_at.
TABLES = {
    "agents": Table("agent_id"),
    "beneficiaries": Table("beneficiary_id"),
    "branches": Table("branch_id"),
    "claims": Table("claim_id", load="incremental"),
    "claim_settlements": Table("claim_settlement_id", load="incremental"),
    "customers": Table("customer_id"),
    "payments": Table("payment_id", load="incremental"),
    "policies": Table("policy_id", load="incremental"),
    "policy_endorsements": Table("policy_endorsement_id", load="incremental"),
    "products": Table("product_id"),
}

TIMESTAMP = {"data_type": "timestamp", "timezone": False}
DATE = {"data_type": "date"}
MONEY = {"data_type": "decimal", "precision": 18, "scale": 2}
BOOLEAN = {"data_type": "bool"}
TEXT = {"data_type": "text"}

# Columns not listed here load as text, which keeps leading zeros in IDs and zip codes.
COLUMN_TYPES = {
    **dict.fromkeys(["created_at", "updated_at"], TIMESTAMP),
    **dict.fromkeys(
        [
            "hire_date",
            "claim_date",
            "settlement_date",
            "date_of_birth",
            "payment_date",
            "issue_date",
            "expiry_date",
            "endorsement_date",
        ],
        DATE,
    ),
    **dict.fromkeys(
        [
            "salary",
            "commission_pct",
            "claim_amount",
            "reserve_amount",
            "settlement_amount",
            "amount",
            "premium_amount",
            "sum_assured",
            "premium_adjustment",
            "min_amount",
            "max_amount",
        ],
        MONEY,
    ),
    "active": BOOLEAN,
}


def read_header(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8") as csv_file:
        return next(csv.reader(csv_file))


def read_rows(path: Path) -> Iterator[dict[str, str | None]]:
    """Yield one dict per row, with empty cells as nulls."""
    with path.open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file, strict=True):
            yield {column: value or None for column, value in row.items()}


# Freezing data types makes a bad value fail the load instead of becoming a null.
@dlt.source(name="coverhouse_csv", max_table_nesting=0, schema_contract={"data_type": "freeze"})
def csv_source(input_dir: Path, window: tuple[datetime, datetime] | None = None):
    """One resource per CSV file.

    With a window, incremental tables load the rows updated from its start up to, but
    not including, its end. Without one, they continue from the last row loaded.
    """
    for name, table in TABLES.items():
        path = input_dir / f"{name}.csv"
        resource = dlt.resource(
            read_rows(path),
            name=f"raw_{name}",
            primary_key=table.primary_key,
            write_disposition="merge" if table.load == "incremental" else "replace",
            # dlt modifies these dicts, so every column needs its own copy.
            # A missing file has no header to read. It fails later, when its rows are read.
            columns={column: dict(COLUMN_TYPES.get(column, TEXT)) for column in read_header(path)}
            if path.is_file()
            else None,
        )
        if table.load == "incremental":
            # ISO timestamps sort correctly as text, so the cursor compares raw CSV values.
            start, end = (bound.strftime("%Y-%m-%d %H:%M:%S") for bound in window) if window else (None, None)
            resource.apply_hints(
                incremental=dlt.sources.incremental("updated_at", initial_value=start, end_value=end)
            )
        yield resource


def build_pipeline(database: Path = DEFAULT_DATABASE) -> dlt.Pipeline:
    return dlt.pipeline(
        pipeline_name="ingest_data",
        destination=dlt.destinations.duckdb(str(database.resolve())),
        dataset_name="raw",
    )


def run(
    input_dir: Path = DEFAULT_INPUT_DIR,
    database: Path = DEFAULT_DATABASE,
    full_refresh: bool = False,
) -> dict[str, int]:
    """Load every CSV file and return the number of rows loaded per table."""
    missing = [name for name in TABLES if not (input_dir / f"{name}.csv").is_file()]
    if missing:
        raise FileNotFoundError(f"Missing CSV files in {input_dir}: {', '.join(missing)}")

    pipeline = build_pipeline(database)
    # dlt would otherwise retry an earlier failed load and ignore the current files.
    pipeline.abort_packages()
    # "drop_data" empties the tables and forgets the last updated_at loaded.
    pipeline.run(csv_source(input_dir), refresh="drop_data" if full_refresh else None)
    loaded = pipeline.last_trace.last_normalize_info.row_counts
    return {f"raw_{name}": loaded.get(f"raw_{name}", 0) for name in TABLES}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument(
        "--full-refresh",
        action="store_true",
        help="reload every table from scratch, including the incremental ones",
    )
    args = parser.parse_args()
    for table, count in run(args.input_dir, args.database, args.full_refresh).items():
        print(f"raw.{table}: {count} rows loaded")


if __name__ == "__main__":
    main()
