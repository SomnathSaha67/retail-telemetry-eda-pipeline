# Retail Telemetry & Exploratory Data Pipeline

An end-to-end Python and SQL data-preparation and exploratory data analysis pipeline built for **Stage A0** ('Online Retail' transaction dataset, Dec 2010 - Dec 2011). It turns raw, messy retail order records into validated tables, a queryable SQLite database, visual charts, and a written summary report.

## What This Does

Raw sales exports from an online store often contain duplicate entries, cancelled orders, missing customer IDs, and extreme one-off bulk purchases. Left untouched, those issues distort revenue totals, customer counts, and trend charts.

This project automatically:
1. **Audits and cleans** raw transaction rows so only valid completed sales remain.

2. **Creates useful metrics** (such as line revenue, order dates, and customer purchase totals).

3. **Stores clean tables in SQLite** and runs SQL queries to answer business questions (monthly trends, top customers by country, and domestic vs international revenue share).

4. **Generates charts and a summary report** so anyone can inspect trends at a glance.

## Pipeline Flow

data/raw/Online Retail.xlsx
        │
        ▼
[1. Validate & Clean]  ──► Audits & removes duplicates, missing CustomerIDs,
        │                   cancellations ('C'), and non-positive qty/price
        ▼
[2. Feature Prep]      ──► Computes line revenue, log-scaled revenue, date parts,
        │                   and customer-level totals + customer summary table
        ▼
[3. SQLite Warehouse]  ──► Saves fact_transactions, dim_customer, dim_country
        │                   with indexes & runs CTE + window SQL queries
        ▼
[4. Charts & Report]   ──► Saves daily trend, top countries, and revenue
                            distribution PNGs + eda_summary_report.md

## Project Layout

- run_pipeline.py : Single command entrypoint that runs the full pipeline end to end.

- src/config.py : Centralizes file paths and directory setup.

- src/pipeline.py : Loads raw Excel data, logs cleaning counts (AuditStats), cleans rows, and builds features/customer summaries.

- src/sql_analytics.py : Writes tables to SQLite, creates indexes, and runs analytical SQL queries.

- src/eda_charts.py : Generates Matplotlib charts and writes outputs/eda_summary_report.md.

- data/raw/ : Put Online Retail.xlsx here (never modified by the pipeline).

- data/processed/ : Generated Parquet, CSV, and SQLite database outputs.

- outputs/ : Generated charts and Markdown summary report.

## Key Data Caveats & Assumptions

- Cancelled & returned items : Invoices starting with 'C' (along with zero/negative quantities or prices) are excluded from completed sales lines so revenue reflects positive forward orders rather than reversals.

- Missing CustomerID rows : Rows without a CustomerID are dropped when building customer-level metrics because a customer cannot be uniquely tracked without an ID; this means guest/unidentified rows are excluded from customer rollups.

- Skewed order & customer values : A small fraction of high-volume buyers account for a large share of spend, pulling averages wll above typical (median) values. Charts include rolling averages and log-scaled views to make skew visible.

- Geographic concentration : Most records come from the United Kingdom, which should be kept in mind when comparing domestic and international segments.

## How to Run

pip install -r requirements.txt
# Place "Online Retail.xlsx" inside data/raw/
# Run the pipeline
python run_pipeline.py

When finished, check:

- data/processed/retail_warehouse.db (SQLite database)

- data/processed/cleaned_transactions.parquet and data/processed/customer_summary.csv

- outputs/charts/ (saved PNG charts)

- outputs/eda_summary_report.md (summary report)