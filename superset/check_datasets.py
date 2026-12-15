"""Check that every Superset dataset in assets/ runs against the published marts.

Each dataset's SQL must run, return every column the dataset lists, and support
each of its metrics. Run it after the publish_marts job:

    python superset/check_datasets.py [path/to/marts.duckdb]
"""

import sys
from pathlib import Path

import duckdb
import yaml

HERE = Path(__file__).resolve().parent


def check(dataset: dict, connection: duckdb.DuckDBPyConnection) -> list[str]:
    source = f"({dataset['sql']})" if dataset.get("sql") else f"{dataset['schema']}.{dataset['table_name']}"
    try:
        returned = {row[0] for row in connection.execute(f"DESCRIBE SELECT * FROM {source} AS dataset").fetchall()}
    except duckdb.Error as error:
        return [f"the query fails: {error}"]

    problems = []
    for column in dataset.get("columns") or []:
        if column.get("expression"):
            expression = column["expression"]
        elif column["column_name"] in returned:
            continue
        else:
            problems.append(f"column {column['column_name']} is not returned by the query")
            continue
        try:
            connection.execute(f"SELECT {expression} FROM {source} AS dataset LIMIT 0")
        except duckdb.Error as error:
            problems.append(f"column {column['column_name']} fails: {error}")
    for metric in dataset.get("metrics") or []:
        try:
            connection.execute(f"SELECT {metric['expression']} FROM {source} AS dataset")
        except duckdb.Error as error:
            problems.append(f"metric {metric['metric_name']} fails: {error}")
    return problems


def main() -> int:
    database = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "data" / "marts.duckdb"
    connection = duckdb.connect(str(database), read_only=True)
    files = sorted((HERE / "assets" / "datasets").rglob("*.yaml"))
    if not files:
        print("No datasets found in superset/assets/datasets.")
        return 1

    failed = False
    for path in files:
        problems = check(yaml.safe_load(path.read_text()), connection)
        print(f"{'FAIL' if problems else 'ok  '} {path.relative_to(HERE)}")
        for problem in problems:
            print(f"     {problem}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
