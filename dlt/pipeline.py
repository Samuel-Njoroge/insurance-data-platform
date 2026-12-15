"""Load the source-system CSV files into the DuckDB `raw` schema with dlt.

The files are read from a local folder or from S3-compatible storage. SOURCE_FILES_URL
chooses which, for example s3://coverhouse/raw; without it the local folder is used.
Settings come from the environment or from the git-ignored .env file at the repository root.

Do not add an `__init__.py` to this folder: it would hide the installed `dlt` package.
"""

import argparse
import csv
import os
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Literal, NamedTuple, TextIO

import dlt
import fsspec
from dotenv import load_dotenv


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_DIR = REPO_ROOT / "ingestion" / "data" / "raw"
DEFAULT_DATABASE = REPO_ROOT / "dbt" / "coverhouse" / "dev.duckdb"

# Settings already in the environment win over the file.
load_dotenv(REPO_ROOT / ".env")


def default_source_files() -> str:
    return os.environ.get("SOURCE_FILES_URL") or str(DEFAULT_INPUT_DIR)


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


class FileVersion(NamedTuple):
    size: int
    tag: str  # changes whenever the file does
    modified: float  # Unix time


class SourceFiles:
    """The folder or bucket that holds one CSV file per table.

    The location is a local path or a URL such as s3://bucket/prefix. S3 access uses
    the standard AWS_* settings, and AWS_ENDPOINT_URL points it at other S3-compatible
    storage such as RustFS.
    """

    def __init__(self, location: str | Path):
        self.location = str(location).rstrip("/")
        self.fs, self.root = fsspec.core.url_to_fs(self.location)

    def url(self, table: str) -> str:
        return f"{self.location}/{table}.csv"

    def open(self, table: str) -> TextIO:
        return self.fs.open(f"{self.root}/{table}.csv", "r", newline="", encoding="utf-8")

    def versions(self) -> dict[str, FileVersion]:
        """The CSV files present, by table name."""
        # Listings are cached, so a long-running process would not see new files.
        self.fs.invalidate_cache(self.root)
        try:
            listing = self.fs.ls(self.root, detail=True)
        except FileNotFoundError:
            return {}
        except Exception as error:
            raise ConnectionError(
                f"Can't read the source files at {self.location}. "
                "If they are in RustFS, start it with storage/start.sh."
            ) from error
        versions = {}
        for entry in listing:
            name = entry["name"].rsplit("/", 1)[-1]
            if entry["type"] != "file" or not name.endswith(".csv"):
                continue
            # Local files have an mtime. Objects have a LastModified time and an ETag,
            # which changes with the content.
            modified = entry["mtime"] if "mtime" in entry else entry["LastModified"].timestamp()
            versions[name.removesuffix(".csv")] = FileVersion(
                size=entry["size"], tag=str(entry.get("ETag") or modified), modified=modified
            )
        return versions

    def missing(self, tables) -> list[str]:
        present = self.versions()
        return [table for table in tables if table not in present]


def read_rows(files: SourceFiles, table: str) -> Iterator:
    """Yield one dict per row, with empty cells as nulls.

    The column types are set from the header when reading starts, so defining the
    source reads nothing. That keeps Dagster loading while the storage is unreachable.
    """
    with files.open(table) as csv_file:
        reader = csv.DictReader(csv_file, strict=True)
        # dlt modifies these dicts, so every column needs its own copy.
        columns = {column: dict(COLUMN_TYPES.get(column, TEXT)) for column in reader.fieldnames or []}
        yield dlt.mark.with_hints([], dlt.mark.make_hints(columns=columns))
        for row in reader:
            yield {column: value or None for column, value in row.items()}


# Freezing data types makes a bad value fail the load instead of becoming a null.
@dlt.source(name="coverhouse_csv", max_table_nesting=0, schema_contract={"data_type": "freeze"})
def csv_source(location: str | Path, window: tuple[datetime, datetime] | None = None):
    """One resource per CSV file.

    With a window, incremental tables load the rows updated from its start up to, but
    not including, its end. Without one, they continue from the last row loaded.
    """
    files = SourceFiles(location)
    for name, table in TABLES.items():
        resource = dlt.resource(
            read_rows(files, name),
            name=f"raw_{name}",
            primary_key=table.primary_key,
            write_disposition="merge" if table.load == "incremental" else "replace",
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
    location: str | Path | None = None,
    database: Path = DEFAULT_DATABASE,
    full_refresh: bool = False,
) -> dict[str, int]:
    """Load every CSV file and return the number of rows loaded per table."""
    location = location or default_source_files()
    missing = SourceFiles(location).missing(TABLES)
    if missing:
        raise FileNotFoundError(f"Missing CSV files in {location}: {', '.join(missing)}")

    pipeline = build_pipeline(database)
    # dlt would otherwise retry an earlier failed load and ignore the current files.
    pipeline.abort_packages()
    # "drop_data" empties the tables and forgets the last updated_at loaded.
    pipeline.run(csv_source(location), refresh="drop_data" if full_refresh else None)
    loaded = pipeline.last_trace.last_normalize_info.row_counts
    return {f"raw_{name}": loaded.get(f"raw_{name}", 0) for name in TABLES}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--source-files",
        help="folder or URL of the CSV files, such as s3://coverhouse/raw (default: SOURCE_FILES_URL, else the local folder)",
    )
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument(
        "--full-refresh",
        action="store_true",
        help="reload every table from scratch, including the incremental ones",
    )
    args = parser.parse_args()
    for table, count in run(args.source_files, args.database, args.full_refresh).items():
        print(f"raw.{table}: {count} rows loaded")


if __name__ == "__main__":
    main()
