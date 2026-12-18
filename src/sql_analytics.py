from pathlib import Path
from typing import Dict
import sqlite3
import pandas as pd


class SQLiteWarehouse:
  """Persists cleaned tables to SQLite and executes analytical SQL queries."""

  def __init__(self, db_path: Path) -> None:
    self.db_path = db_path

  def write_tables(self, transactions_df: pd.DataFrame, customers_df: pd.DataFrame) -> None:
    """Write transactions, customer summary, and normalized country lookup to SQLite."""
    tx_sql = transactions_df.copy()
    tx_sql["InvoiceDate"] = tx_sql["InvoiceDate"].dt.strftime("%Y-%m-%d %H:%M:%S")
    tx_sql["InvoiceDateOnly"] = tx_sql["InvoiceDateOnly"].dt.strftime("Y-%m-%d")

    cust_sql = customers_df.copy()
    cust_sql["first_purchase"] = cust_sql["first_purchase"].dt.strftime("%Y-%m-%d %H:%M:%S")
    cust_sql["last_purchase"] = cust_sql["last_purchase"].dt.strftime("%Y-%m-%d %H:%M:%S")

    # Lookup table for a multi-table SQL JOIN
    countries_df = (
      tx_sql[["Country"]]
      .drop_duplicates()
      .sort_values("Country")
      .reset_index(drop=True)
    )
    countries_df["country_id"] = countries_df.index + 1
    countries_df["region_tier"] = countries_df["Country"].apply(
      lambda c: "Domestic (UK)" if c == "United Kingdom" else "International"
    )

    with sqlite3.connect(self.db_path) as conn:
      countries_df.to_sql("dim_country", conn, if_exists="replace", index=False)
      cust_sql.to_sql("dim_customer", conn, if_exists="replace", index=False)
      tx_sql.to_sql("fact_transactions", conn, if_exists="replace", index=False)

      conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_customer ON fact_transactions(CustomerID);")
      conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_date ON fact_transactions(InvoiceDateOnly);")
      conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_country ON fact_transactions(Country);")
      conn.commit()

  def run_queries(self) -> Dict[str, pd.DataFrame]:
      """Run analytical queries using aggregations, joins, and window functions."""
      queries: Dict[str, str] = {
        "monthly_revenue_and_mom": """
            WITH monthly AS (
              SELECT 
                YearMonth,
                COUNT(DISTINCT InvoiceNo) AS orders,
                COUNT(*) AS line_items,
                ROUND(SUM(LineRevenue), 2) AS revenue
              FROM fact_transactions
              GROUP BY YearMonth
            )
            SELECT 
              YearMonth,
              orders,
              line_items,
              revenue,
              LAG(revenue) OVER (ORDER BY YearMonth) AS prev_month_revenue,
              ROUND(
                100.0 * (revenue - LAG(revenue) OVER (ORDER BY YearMonth))
                / NULLIF(LAG(revenue) OVER (ORDER BY YearMonth), 0),
                2
              ) AS mom_growth_pct
            FROM monthly
            ORDER BY YearMonth;
        """,
        "top_customers_by_country_rank": """
            WITH ranked_customers AS (
              SELECT
                c.CustomerID,
                c.primary_country AS Country,
                dc.region_tier,
                c.total_orders,
                ROUND(c.total_revenue, 2) AS total_revenue,
                DENSE_RANK() OVER (
                  PARTITION BY c.primary_country
                  ORDER BY c.total_revenue DESC
                ) AS country_revenue_rank
              FROM dim_customer c
              LEFT JOIN dim_country dc
                ON c.primary_country = dc.Country
            )
            SELECT
              CustomerID,
              Country,
              region_tier,
              total_orders,
              total_revenue,
              country_revenue_rank
            FROM ranked_customers
            WHERE country_revenue_rank <= 3
              AND Country IN ('United Kingdom', 'Germany', 'France', 'EIRE', 'Netherlands')
            ORDER BY Country, country_revenue_rank;
        """,
        "region_tier_summary": """
            SELECT 
              dc.region_tier,
              COUNT(DISTINCT f.CustomerID) AS unique_customers,
              COUNT(DISTINCT f.InvoiceNo) AS unique_orders,
              ROUND(SUM(f.LineRevenue), 2) AS total_revenue,
              ROUND(
                100.0 * SUM(f.LineRevenue) / SUM(SUM(f.LineRevenue)) OVER (),
                2
              ) AS revenue_share_pct
            FROM fact_transactions f
            INNER JOIN dim_country dc
              ON f.Country = dc.Country
            GROUP BY dc.region_tier
            ORDER BY total_revenue DESC;
        """
      }

      results: Dict[str, pd.DataFrame] = {}
      with sqlite3.connect(self.db_path) as conn:
        for name, sql in queries.items():
          results[name] = pd.read_sql_query(sql, conn)
      return results