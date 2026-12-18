from pathlib import Path
from typing import Dict
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

class EDAReporter:
  """Generates Matplotlib charts and writes a markdown EDA report."""

  def __init__(self, clean_df: pd.DataFrame, customers_df: pd.DataFrame, charts_dir: Path) -> None:
    self.clean_df = clean_df
    self.customers_df = customers_df
    self.charts_dir = charts_dir

  def plot_daily_revenue(self) -> Path:
    daily = (
      self.clean_df.groupby("InvoiceDateOnly", as_index=False)["LineRevenue"]
      .sum()
      .sort_values("InvoiceDateOnly")
    )
    daily["rolling_14d_avg"] = daily["LineRevenue"].rolling(window=14, min_periods=1).mean()

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(daily["InvoiceDateOnly"], daily["LineRevenue"], alpha=0.45, label="Daily Revenue")
    ax.plot(
      daily["InvoiceDateOnly"],
      daily["rolling_14d_avg"],
      linewidth=2.0,
      label="14-Day Rolling Mean"
    )
    ax.set_title("Daily Cleaned Revenue & 14-Day Rolling Average")
    ax.set_xlabel("Invoice Date")
    ax.set_ylabel("Revenue")
    ax.legend()
    ax.grid(True, alpha=0.25)
    fig.tight_layout()

    out_path = self.charts_dir / "daily_revenue_trend.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
  
  def plot_top_countries(self, top_n: int = 10) -> Path:
    by_country = (
      self.clean_df.groupby("Country", as_index=False)["LineRevenue"]
      .sum()
      .sort_values("LineRevenue", ascending=False)
      .head(top_n)
      .iloc[::-1]
    )

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.barh(by_country["Country"], by_country["LineRevenue"])
    ax.set_title(f"Top {top_n} Countries by Cleaned Revenue")
    ax.set_xlabel("Total Revenue")
    ax.set_ylabel("Country")
    ax.grid(True, axis="x", alpha=0.25)
    fig.tight_layout()

    out_path = self.charts_dir / "top_countries_revenue.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
  
  def plot_customer_revenue_dist(self) -> Path:
    rev = self.customers_df["total_revenue"].to_numpy(dtype=np.float64)
    log_rev = np.log1p(np.clip(rev, a_min=0.0, a_max=None))

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(log_rev, bins=40, edgecolor="black", alpha=0.8)
    ax.set_title("Customer Total Revenue Distribution (log1p Scale)")
    ax.set_xlabel("log(1 + Customer Total Revenue)")
    ax.set_ylabel("Number of Customers")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()

    out_path = self.charts_dir / "customer_order_value_dist.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
  
  def write_markdown_report(
      self, 
      report_path: Path,
      metrics: Dict[str, float | int],
      audit_dict: Dict[str, int],
      sql_results: Dict[str, pd.DataFrame]
  ) -> None:
    """Write a concise EDA markdown report summarizing data quality and SQL findings."""
    lines = [
            "# Stage A0 — EDA & Data Quality Summary Report",
            "",
            "## 1. Ingestion & Cleaning Audit",
            f"- **Raw rows loaded:** {audit_dict['raw_rows']:,}",
            f"- **Exact duplicates removed:** {audit_dict['exact_duplicates_removed']:,}",
            f"- **Rows missing CustomerID dropped:** {audit_dict['missing_customer_id_dropped']:,}",
            f"- **Cancelled ('C') or non-positive Quantity rows dropped:** {audit_dict['cancelled_or_non_positive_qty_dropped']:,}",
            f"- **Non-positive UnitPrice rows dropped:** {audit_dict['non_positive_price_dropped']:,}",
            f"- **Clean rows retained:** {metrics['clean_rows']:,} ({metrics['retention_pct']}%)",
            "",
            "## 2. Cleaned Dataset Overview",
            f"- **Date span:** {metrics['date_min']} to {metrics['date_max']}",
            f"- **Unique customers:** {metrics['unique_customers']:,}",
            f"- **Unique invoices:** {metrics['unique_invoices']:,}",
            f"- **Unique stock codes:** {metrics['unique_products']:,}",
            f"- **Unique countries:** {metrics['unique_countries']:,}",
            f"- **Total cleaned revenue:** {metrics['total_revenue']:,.2f}",
            f"- **Line revenue mean vs. median:** {metrics['mean_line_revenue']:,.2f} vs. {metrics['median_line_revenue']:,.2f}",
            "",
            "## 3. SQL Query Highlights",
            "### Region Tier Breakdown",
            sql_results["region_tier_summary"].to_markdown(index=False),
            "",
            "### Monthly Revenue & Month-over-Month Growth",
            sql_results["monthly_revenue_and_mom"].to_markdown(index=False),
        ]
    report_path.write_text("\n".join(lines), encoding="utf-8")