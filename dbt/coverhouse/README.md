# Coverhouse

This project uses dbt v2.0.9, distributed as the `dbt` Python package.
Install the repository's `requirements.txt` in a clean virtual environment.
Do not install `dbt-core` v1 or `dbt-duckdb` alongside it: v2 includes
the DuckDB adapter, and overlapping Python packages can break the CLI.

From the repository root, verify the installation with:

```bash
dbt --version
cd dbt/coverhouse
dbt debug
```

The default connection is DuckDB, configured in `profiles.yml` in this folder.
It reads and writes `dev.duckdb`. Run dbt from `dbt/coverhouse` so that both
files are found. DuckDB allows one writer at a time, so close other programs
that have `dev.duckdb` open (DBeaver, for example) before running dbt.

Each layer has its own schema: `raw` (tables prefixed `raw_`), `staging`,
`intermediate` and `mart`. The model schemas are set per folder in
`dbt_project.yml`. Inside `mart`, models are split into `dimensions` (`dim_`)
and `facts` (`fct_`).

Load the raw CSV files into the `raw` schema before the first build, and again
whenever the files change. From the repository root:

```bash
python ingestion/load_raw.py
cd dbt/coverhouse
dbt build
```

The `version` field in `dbt_project.yml` is the Coverhouse project version;
`require-dbt-version` constrains the dbt engine version.

### Using the starter project

Try running the following commands:
- dbt run
- dbt test


### Resources:
- Learn more about dbt [in the docs](https://docs.getdbt.com/docs/introduction)
- Check out [Discourse](https://discourse.getdbt.com/) for commonly asked questions and answers
- Join the [chat](https://community.getdbt.com/) on Slack for live discussions and support
- Find [dbt events](https://events.getdbt.com) near you
- Check out [the blog](https://blog.getdbt.com/) for the latest news on dbt's development and best practices
