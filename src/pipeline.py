from dataclasses import dataclass
from typing import Dict
import numpy as np
import pandas as pd


@dataclass
class AuditStats:
  """Tracks row counts and anomalies across cleaning steps."""

  raw_rows: int
  exact_duplicates_removed: int
  missing_customer_id_dropped: int
  cancelled_or_non_positive_qty_dropped: int
  non_positive_price_dropped: int
  clean_rows: int


class RetailDataPipeline:
  """Ingests, validates, cleans, and engineers vectorized features for Online Retail."""

  def __init__(self, excel_path: str, sheet_name: str = "Online Retail") -> None:
    self.excel_path = excel_path
    self.sheet_name = sheet_name
    self.raw_df: pd.DataFrame | None = None
    self.clean_df: pd.DataFrame | None = None
    self.audit: AuditStats | None = None
    
  def load_raw(self) -> pd.DataFrame:
    """Load the Excel sheet and standardize column names."""
    df = pd.read_excel(self.excel_path, sheet_name=self.sheet_name, engine="openpyxl")
    df.columns = [col.strip() for col in df.columns]
    self.raw_df = df
    return df
  
  def validate_and_clean(self) -> pd.DataFrame:
    """Remove duplicates, invalid transactions, and missing CustomerIDs cleanly."""
    if self.raw_df is None:
      raise RuntimeError("Call load_raw() before validate_and_clean().")
    
    df = self.raw_df.copy()
    raw_rows = len(df)

    # 1. Drop exact duplicate rows
    df_no_dup = df.drop_duplicates().copy()
    dup_removed = raw_rows - len(df_no_dup)

    # 2. Drop rows missing CustomerID (needed for customer-level repeat/value analysis)
    has_customer = df_no_dup["CustomerID"].notna()
    missing_cust_dropped = int((~has_customer).sum())
    df_cust = df_no_dup.loc[has_customer].copy()

    # Standardize string columns and cast CustomerID to clean integer
    df_cust["InvoiceNo"] = df_cust["InvoiceNo"].astype(str).str.strip()
    df_cust["StockCode"] = df_cust["StockCode"].astype(str).str.strip().str.upper()
    df_cust["Description"] = (
      df_cust["Description"].fillna("UNKNOWN_ITEM").astype(str).str.strip()
    )
    df_cust["Country"] = df_cust["Country"].astype(str).str.strip()
    df_cust["CustomerID"] = df_cust["CustomerID"].astype(np.int64)
    df_cust["InvoiceDate"] = pd.to_datetime(df_cust["InvoiceDate"], errors="coerce")
    df_cust = df_cust.dropna(subset=["InvoiceDate"]).copy()

    # 3. Filter out cancelled invoices ('C' prefix) and non-positive quantities
    is_cancelled = df_cust["InvoiceNo"].str.startswith("C")
    valid_qty = (~is_cancelled) & (df_cust["Quantity"] > 0)
    qty_dropped = int((~valid_qty).sum())
    df_qty = df_cust.loc[valid_qty].copy()

    # 4. Filter out non-positive unti prices
    valid_price = df_qty["UnitPrice"] > 0.0
    price_dropped = int((~valid_price).sum())
    clean = df_qty.loc[valid_price].copy()

    # Vectorized feature engineering with NumPy anf pandas
    qty_arr = clean["Quantity"].to_numpy(dtype=np.float64)
    price_arr = clean["UnitPrice"].to_numpy(dtype=np.float64)
    line_revenue = qty_arr * price_arr

    clean["LineRevenue"] = line_revenue
    clean["LogLineRevenue"] = np.log1p(line_revenue)
    clean["InvoiceDateOnly"] = clean["InvoiceDate"].dt.normalize()
    clean["YearMonth"] = clean["InvoiceDate"].dt.to_period("M").astype(str)
    clean["DayOfWeek"] = clean["InvoiceDate"].dt.day_name()
    clean["Hour"] = clean["InvoiceDate"].dt.hour

    # Customer-level cumulative spend and order count via groupby + transform
    clean = clean.sort_values(["CustomerID", "InvoiceDate", "InvoiceNo"]).reset_index(drop=True)
    clean["CustomerTotalSpend"] = clean.groupby("CustomerID")["LineRevenue"].transform("sum")
    clean["CustomerOrderCount"] = clean.groupby("CustomerID")["InvoiceNo"].transform("nunique")
    clean["IsRepeatCustomer"] = np.where(clean["CustomerOrderCount"] > 1, 1, 0)

    self.clean_df = clean
    self.audit = AuditStats(
      raw_rows=raw_rows,
      exact_duplicates_removed=dup_removed,
      missing_customer_id_dropped=missing_cust_dropped,
      cancelled_or_non_positive_qty_dropped=qty_dropped,
      non_positive_price_dropped=price_dropped,
      clean_rows=len(clean)
    )
    return clean
  
  def build_customer_summary(self) -> pd.DataFrame:
    """Aggregate cleaned line items to one summary row per CustomerID."""
    if self.clean_df is None:
      raise RuntimeError("Call validate_and_clean() before build_customer_summary().")
    
    summary = (
      self.clean_df.groupby("CustomerID", as_index=False).agg(
        primary_country=("Country", lambda s: s.mode().iloc[0] if not s.mode().empty else "Unknown"),
        total_orders=("InvoiceNo", "nunique"),
        total_items_sold=("Quantity", "sum"),
        total_revenue=("LineRevenue", "sum"),
        avg_line_revenue=("LineRevenue", "mean"),
        first_purchase=("InvoiceDate", "min"),
        last_purchase=("InvoiceDate", "max")
      )
    )
    summary["tenure_days"] = (
      (summary["last_purchase"] - summary["first_purchase"]).dt.total_seconds() / 86400.0
    ).round(2)
    summary = summary.sort_values("total_revenue", ascending=False).reset_index(drop=True)
    return summary
  
  def summary_dict(self) -> Dict[str, float | int]:
    """Return headline metrics from cleaned data for reporting."""
    if self.clean_df is None or self.audit is None:
      raise RuntimeError("Pipeline has not been run yet.")
    
    df = self.clean_df
    return {
      "raw_rows": self.audit.raw_rows,
      "clean_rows": self.audit.clean_rows,
      "retention_pct": round(100.0 * self.audit.clean_rows / self.audit.raw_rows, 2),
      "unique_customers": int(df["CustomerID"].nunique()),
      "unique_invoices": int(df["InvoiceNo"].nunique()),
      "unique_products": int(df["StockCode"].nunique()),
      "unique_countries": int(df["Country"].nunique()),
      "total_revenue": round(float(df["LineRevenue"].sum()), 2),
      "median_line_revenue": round(float(df["LineRevenue"].median()), 2),
      "mean_line_revenue": round(float(df["LineRevenue"].mean()), 2),
      "date_min": str(df["InvoiceDate"].min()),
      "date_max": str(df["InvoiceDate"].max())
    }