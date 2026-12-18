from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class PipelineConfig:
  """Immutable configuration paths and thresholds for the data pipeline."""

  project_root: Path = Path(__file__).resolve().parent.parent
  raw_excel_path: Path = project_root / "data" / "raw" / "Online Retail.xlsx"
  sheet_name: str = "Online Retail"
  processed_dir: Path = project_root / "data" / "processed"
  charts_dir: Path = project_root / "outputs" / "charts"
  report_path: Path = project_root / "outputs" / "eda_summary_report.md"

  @property
  def db_path(self) -> Path:
    return self.processed_dir / "retail_warehouse.db"
  
  @property
  def cleaned_parquet_path(self) -> Path:
    return self.processed_dir / "cleaned_transactions.parquet"
  
  @property
  def customer_csv_path(self) -> Path:
    return self.processed_dir / "customer_summary.csv"
  
  def ensure_directories(self) -> None:
    """Create output directories idempotently."""
    self.processed_dir.mkdir(parents=True, exist_ok=True)
    self.charts_dir.mkdir(parents=True, exist_ok=True)
    self.report_path.parent.mkdir(parents=True, exist_ok=True)
    