from dataclasses import asdict
from src.config import PipelineConfig
from src.eda_charts import EDAReporter
from src.pipeline import RetailDataPipeline
from src.sql_analytics import SQLiteWarehouse


def main() -> None:
  cfg = PipelineConfig()
  cfg.ensure_directories()

  if not cfg.raw_excel_path.exists():
    raise FileNotFoundError(
      f"Expected dataset at {cfg.raw_excel_path}. Place 'Online Retail.xlsx' in data/raw/."
    )
  
  pipeline = RetailDataPipeline(excel_path=str(cfg.raw_excel_path), sheet_name=cfg.sheet_name)
  pipeline.load_raw()
  clean_df = pipeline.validate_and_clean()
  customers_df = pipeline.build_customer_summary()

  # Save processed artifacts
  clean_df.to_parquet(cfg.cleaned_parquet_path, index=False)
  customers_df.to_csv(cfg.customer_csv_path, index=False)

  # Persist to SQLite and run analytical SQL queries
  warehouse = SQLiteWarehouse(cfg.db_path)
  warehouse.write_tables(clean_df, customers_df)
  sql_results = warehouse.run_queries()

  # Genarte charts and summary report
  reporter = EDAReporter(clean_df=clean_df, customers_df=customers_df, charts_dir=cfg.charts_dir)
  reporter.plot_daily_revenue()
  reporter.plot_top_countries(top_n=10)
  reporter.plot_customer_revenue_dist()

  metrics = pipeline.summary_dict()
  audit_dict = asdict(pipeline.audit) if pipeline.audit is not None else {}
  reporter.write_markdown_report(
    report_path=cfg.report_path,
    metrics=metrics,
    audit_dict=audit_dict,
    sql_results=sql_results
  )

  print("Pipeline completed successfully.")
  print(f"Clean rows: {metrics['clean_rows']:,} | Unique customers: {metrics['unique_customers']:,}")
  print(f"SQLite DB: {cfg.db_path}")
  print(f"EDA report: {cfg.report_path}")

if __name__ == "__main__":
  main()