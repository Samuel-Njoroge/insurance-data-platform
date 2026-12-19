# Insurance Analytics Data Platform

A modern, end-to-end analytics platform for the insurance industry built using an open-source data stack. 

This project demonstrates how to orchestrate, transform, validate, and visualize insurance data using best-in-class tools.

## Overview

Insurance organizations generate large volumes of data from multiple operational systems such as:

- Policy Administration
- Claims Management
- Customer Relationship Management (CRM)
- Billing Systems
- Agent & Broker Portals
- Third-party data providers

This platform centralizes, transforms, validates, and exposes trusted analytics for business users through an automated data pipeline.

## Architecture

```
                +----------------------+
                |   Source Systems     |
                |----------------------|
                | Policies             |
                | Claims               |
                | Customers            |
                | Billing              |
                | External APIs        |
                +----------+-----------+
                           |
                           |
                    Data Ingestion
                           |
                           ▼
                +----------------------+
                | Data Warehouse/Lake  |
                +----------+-----------+
                           |
                 Dagster Orchestration
                           |
                           ▼
                 +--------------------+
                 |       dbt          |
                 | Data Transformation|
                 +----------+---------+
                           |
             Great Expectations Tests
                           |
                           ▼
                Curated Analytics Layer
                           |
                           ▼
                Apache Superset Dashboards
```

## Technology Stack

| Layer | Technology | Purpose |
|--------|------------|---------|
| Ingestion | dlt | Data ingestion |
| Orchestration | Dagster | Pipeline scheduling and orchestration |
| Transformation | dbt | SQL-based data transformation |
| Data Quality | dbt tests, Dagster asset checks | Data validation and testing |
| Monitoring | Grafana | Pipeline health dashboards and alerts |
| Visualization | Apache Superset | Dashboards and business intelligence |




## Data Pipeline

The analytics platform follows a Medallion architecture.

## Bronze Layer

Raw data ingested directly from source systems.

Characteristics:

- Immutable
- Historical
- Minimal transformations
- Source-aligned schema

Examples:

- Raw policy records
- Raw claims
- Customer master
- Premium transactions

## Silver Layer

Cleaned and standardized datasets.

Transformations include:

- Data cleansing
- Deduplication
- Standardized naming
- Type conversions
- Business rule enforcement
- Reference data enrichment

## Gold Layer

Business-ready analytical models optimized for reporting.

Example marts:

- Claims Analytics
- Policy Analytics
- Customer Analytics
- Financial Reporting
- Underwriting Performance
- Sales Performance

## Components

## 1. Dagster

Dagster is responsible for:

- Pipeline orchestration
- Asset management
- Job scheduling
- Dependency management
- Monitoring
- Alerting
- Metadata tracking

Typical jobs include:

- Daily policy ingestion
- Claims processing
- Premium aggregation
- Customer dimension refresh
- Data quality execution
- dbt model execution


## 2. dbt

dbt performs all SQL transformations.

Model layers include:

### Staging

- Source cleaning
- Column renaming
- Type casting

### Intermediate

- Business logic
- Data joins
- Derived metrics

### Marts

Business-facing tables optimized for analytics.

Examples:

```
dim_customers, dim_products, dim_agents, dim_branches, dim_beneficiaries
fct_policies, fct_claims, fct_claim_settlements, fct_payments,
fct_policy_endorsements, fct_finance, fct_sales
```


## 3. Great Expectations

Ensures data quality across the pipeline.

Example validations:

### Completeness

- No missing Policy IDs
- No missing Customer IDs

### Uniqueness

- Policy Number is unique
- Claim Number is unique

### Validity

Premium Amount > 0

Claim Amount >= 0

Policy Status in:

- Active
- Cancelled
- Expired
- Pending

### Referential Integrity

Every Claim must reference an existing Policy.

### Freshness

Daily datasets must arrive before SLA.


## 4. Apache Superset

Provides interactive dashboards for business users.

Example dashboards include:

### Executive Dashboard

- Total Premium
- Total Claims
- Loss Ratio
- Active Policies
- Revenue Trends

### Claims Dashboard

- Claims by Region
- Claims by Product
- Fraud Indicators
- Average Settlement Time
- Claims Severity

### Policy Dashboard

- New Policies
- Renewals
- Lapse Rate
- Product Mix

### Sales Dashboard

- Premium by Agent
- Sales Performance
- Conversion Rate
- Regional Sales
  

# Example Data Flow

```
Policies CSV/API
        │
        ▼
Dagster Ingestion
        │
        ▼
Raw Warehouse Tables
        │
        ▼
dbt Staging Models
        │
        ▼
dbt Intermediate Models
        │
        ▼
Great Expectations Validation
        │
        ▼
Gold Analytical Models
        │
        ▼
Apache Superset Dashboards
```


## Data Quality Strategy

Data quality checks are executed:

- During ingestion
- After transformations
- Before publishing analytical models

Validation categories include:

- Completeness
- Accuracy
- Consistency
- Timeliness
- Validity
- Uniqueness
- Referential Integrity

Failed validations prevent downstream publication.


## Business Metrics

Example KPIs include:

### Policy Metrics

- Policies Sold
- Active Policies
- Policy Renewal Rate
- Policy Lapse Rate

### Claims Metrics

- Claims Frequency
- Claims Severity
- Average Claim Cost
- Average Settlement Time
- Loss Ratio

### Financial Metrics

- Gross Written Premium
- Earned Premium
- Incurred Claims
- Combined Ratio
- Operating Margin

### Customer Metrics

- Customer Lifetime Value
- Customer Retention
- Net Promoter Score (NPS)
- Customer Growth


## Deployment

The platform can be deployed using Docker Compose or Kubernetes.

Example services:

- Dagster
- dbt
- PostgreSQL / Snowflake / BigQuery
- Great Expectations
- Apache Superset


## CI/CD

GitHub Actions runs [.github/workflows/ci.yml](.github/workflows/ci.yml) on every
pull request and every push to `main`. It builds the whole platform from the CSV files
in `ingestion/data/raw`, in a new database:

1. Loads the raw tables with dlt from the local folder, then uploads the files to a
   RustFS service and reloads every table from the bucket.
2. Builds and tests every dbt model.
3. Checks the Dagster definitions and runs the Dagster tests.
4. Runs the `publish_marts` job, then checks every Superset dataset against its output.
5. Imports the Superset dashboards into an empty Superset, in a separate job.

A failure in any step fails the check. To check dataset changes on your own machine,
run `python superset/check_datasets.py` after `publish_marts`.


## Future Enhancements

- Real-time streaming pipelines
- Machine Learning for fraud detection
- Predictive claims analytics
- Customer churn prediction
- Premium forecasting
- Automated anomaly detection
- Data catalog integration
- Role-based access control
- Data lineage visualization


## Getting Started

You need Python 3.12 and Docker. Grafana and RustFS run in Docker.

### Install

```bash
git clone https://github.com/Samuel-Njoroge/insurance-data-platform.git
cd insurance-data-platform
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

Superset installs itself into `superset/.venv` the first time it starts.

### Start everything

```bash
make up
```

| Service | Address |
|---|---|
| Dagster | http://localhost:3000 |
| Superset | http://localhost:8088, user `admin`, password in `superset/.env` |
| Grafana (pipeline health and alerts) | http://localhost:3001, user `admin`, password in `grafana/.env` |
| RustFS (only with the source files in it) | http://127.0.0.1:9001/rustfs/console/ |

Then, in Dagster, run `ingest_reference` and `ingest_transactions` with every partition
selected. The staging, intermediate, mart and publish jobs follow by themselves, and the
**Executive overview** dashboard in Superset shows the result.

| Command | What it does |
|---|---|
| `make up` | Starts Dagster, Superset and Grafana, and RustFS if the source files are in it |
| `make up-storage` | Also moves the source files to RustFS ([storage/README.md](storage/README.md)) |
| `make status` | Shows what is running, its address and its memory |
| `make logs` | Follows the logs. One service: `tools/platform.sh logs dagster` |
| `make down` | Stops everything. Data is kept |

Logs are in `.run/logs`. Each service can also be started on its own with its
`start.sh`: see [dagster/README.md](dagster/README.md),
[superset/README.md](superset/README.md) and [grafana/README.md](grafana/README.md).


## Key Benefits

- Modular architecture
- Automated orchestration
- Reliable data quality
- Scalable transformations
- Self-service analytics
- Reusable data models
- Business-ready dashboards
- Open-source technology stack


## Contributing

Contributions are welcome.

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Submit a pull request


## License

This project is licensed under the MIT License.
