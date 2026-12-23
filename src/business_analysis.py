"""Stage 05 – Business Data Analysis & Static Executive Charts.

Executes all 18 analytical SQL queries against ShopSphere_Ecommerce_DB (MySQL 8
or SQLite dev fallback), ensures zero double-counting of orders or payments,
exports reports/business_analysis_report.xlsx, and saves Matplotlib/Seaborn charts
under reports/charts/.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for headless execution
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import config
from src.utils import get_db_engine, write_styled_excel


CHARTS_DIR = config.REPORTS_DIR / "charts"


def _month_expr(backend: str) -> str:
    return "DATE_FORMAT(order_date, '%Y-%m')" if backend == "mysql" else "strftime('%Y-%m', order_date)"


def build_queries(backend: str) -> dict[str, str]:
    """Return all 18 business analysis queries adapted cleanly to MySQL or SQLite dialect."""
    mexpr = _month_expr(backend)
    return {
        "01_Website_Orders": """
            SELECT COUNT(DISTINCT order_id) AS total_website_orders
            FROM Orders
            WHERE source_system = 'WEBSITE'
        """,
        "02_Mobile_Orders": """
            SELECT COUNT(DISTINCT order_id) AS total_mobile_orders
            FROM Orders
            WHERE source_system = 'MOBILE'
        """,
        "03_Total_Orders": """
            SELECT
                source_system,
                COUNT(DISTINCT order_id) AS order_count,
                ROUND(100.0 * COUNT(DISTINCT order_id) / (SELECT COUNT(DISTINCT order_id) FROM Orders), 2) AS share_pct
            FROM Orders
            GROUP BY source_system
            UNION ALL
            SELECT 'TOTAL', COUNT(DISTINCT order_id), 100.00
            FROM Orders
        """,
        "04_Total_Revenue": """
            SELECT
                COUNT(DISTINCT order_id) AS total_orders,
                ROUND(SUM(order_amount), 2) AS gross_order_value,
                ROUND(SUM(CASE WHEN order_status NOT IN ('CANCELLED', 'RETURNED') THEN order_amount ELSE 0 END), 2) AS net_valid_revenue,
                ROUND(AVG(CASE WHEN order_status NOT IN ('CANCELLED', 'RETURNED') THEN order_amount END), 2) AS avg_order_value
            FROM Orders
        """,
        "05_Sales_By_Category": """
            SELECT
                p.category,
                COUNT(DISTINCT o.order_id) AS total_orders,
                SUM(oi.quantity) AS units_sold,
                ROUND(SUM(oi.line_total), 2) AS category_revenue
            FROM Order_Items oi
            INNER JOIN Orders o ON oi.order_id = o.order_id
            INNER JOIN Products p ON oi.product_id = p.product_id
            WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
            GROUP BY p.category
            ORDER BY category_revenue DESC
        """,
        "06_Top10_Products": """
            SELECT
                p.product_id,
                p.product_name,
                p.category,
                p.brand,
                SUM(oi.quantity) AS units_sold,
                COUNT(DISTINCT o.order_id) AS order_count,
                ROUND(SUM(oi.line_total), 2) AS total_revenue
            FROM Order_Items oi
            INNER JOIN Orders o ON oi.order_id = o.order_id
            INNER JOIN Products p ON oi.product_id = p.product_id
            WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
            GROUP BY p.product_id, p.product_name, p.category, p.brand
            ORDER BY total_revenue DESC
            LIMIT 10
        """,
        "07_Top10_Customers": """
            SELECT
                c.customer_id,
                c.customer_name,
                c.city,
                COUNT(DISTINCT o.order_id) AS total_orders,
                ROUND(SUM(o.order_amount), 2) AS total_purchase_value
            FROM Orders o
            INNER JOIN Customers c ON o.customer_id = c.customer_id
            WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
            GROUP BY c.customer_id, c.customer_name, c.city
            ORDER BY total_purchase_value DESC
            LIMIT 10
        """,
        "08_Daily_Revenue": """
            SELECT
                order_date,
                COUNT(DISTINCT order_id) AS order_count,
                ROUND(SUM(order_amount), 2) AS daily_revenue
            FROM Orders
            WHERE order_status NOT IN ('CANCELLED', 'RETURNED')
            GROUP BY order_date
            ORDER BY order_date
        """,
        "09_Monthly_Revenue": f"""
            SELECT
                {mexpr} AS revenue_month,
                COUNT(DISTINCT order_id) AS total_orders,
                ROUND(SUM(CASE WHEN source_system = 'WEBSITE' THEN order_amount ELSE 0 END), 2) AS website_revenue,
                ROUND(SUM(CASE WHEN source_system = 'MOBILE' THEN order_amount ELSE 0 END), 2) AS mobile_revenue,
                ROUND(SUM(order_amount), 2) AS total_revenue
            FROM Orders
            WHERE order_status NOT IN ('CANCELLED', 'RETURNED')
            GROUP BY {mexpr}
            ORDER BY revenue_month
        """,
        "10_Payment_Method_Summary": """
            SELECT
                payment_method,
                COUNT(payment_id) AS transaction_count,
                SUM(CASE WHEN payment_status = 'SUCCESS' THEN 1 ELSE 0 END) AS successful_txns,
                SUM(CASE WHEN payment_status = 'FAILED' THEN 1 ELSE 0 END) AS failed_txns,
                ROUND(SUM(CASE WHEN payment_status = 'SUCCESS' THEN payment_amount ELSE 0 END), 2) AS successful_amount
            FROM Payments
            GROUP BY payment_method
            ORDER BY successful_amount DESC
        """,
        "11_Failed_Payments": """
            SELECT
                pm.payment_id,
                pm.order_id,
                o.source_system,
                c.customer_name,
                c.city,
                pm.payment_date,
                pm.payment_method,
                pm.payment_amount,
                o.order_status
            FROM Payments pm
            INNER JOIN Orders o ON pm.order_id = o.order_id
            INNER JOIN Customers c ON o.customer_id = c.customer_id
            WHERE pm.payment_status = 'FAILED'
            ORDER BY pm.payment_date DESC
        """,
        "12_Cancelled_Orders": """
            SELECT
                o.order_id,
                o.source_system,
                o.customer_id,
                c.customer_name,
                c.city,
                o.order_date,
                o.order_amount,
                COALESCE(pm.payment_status, 'NO_PAYMENT') AS payment_status
            FROM Orders o
            INNER JOIN Customers c ON o.customer_id = c.customer_id
            LEFT JOIN (
                SELECT order_id, MAX(CASE WHEN payment_status = 'SUCCESS' THEN 'SUCCESS' ELSE payment_status END) AS payment_status
                FROM Payments
                GROUP BY order_id
            ) pm ON o.order_id = pm.order_id
            WHERE o.order_status = 'CANCELLED'
            ORDER BY o.order_date DESC
        """,
        "13_Pending_Delivery": """
            SELECT
                o.order_id,
                o.source_system,
                c.customer_name,
                c.city,
                o.order_date,
                o.order_amount,
                o.order_status,
                COALESCE(d.delivery_status, 'NO_DELIVERY_RECORD') AS delivery_status
            FROM Orders o
            INNER JOIN Customers c ON o.customer_id = c.customer_id
            LEFT JOIN (
                SELECT order_id, MAX(delivery_status) AS delivery_status
                FROM Deliveries
                GROUP BY order_id
            ) d ON o.order_id = d.order_id
            WHERE o.order_status NOT IN ('DELIVERED', 'CANCELLED', 'RETURNED')
              AND COALESCE(d.delivery_status, 'NO_DELIVERY_RECORD') NOT IN ('DELIVERED', 'RETURNED', 'CANCELLED')
            ORDER BY o.order_date
        """,
        "14_Delivered_vs_Returned": """
            SELECT
                o.order_status,
                COUNT(DISTINCT o.order_id) AS order_count,
                ROUND(SUM(o.order_amount), 2) AS total_value
            FROM Orders o
            WHERE o.order_status IN ('DELIVERED', 'RETURNED')
            GROUP BY o.order_status
        """,
        "15_City_Sales_Summary": """
            SELECT
                c.city,
                COUNT(DISTINCT c.customer_id) AS registered_customers,
                COUNT(DISTINCT CASE WHEN o.order_status NOT IN ('CANCELLED', 'RETURNED') THEN o.order_id END) AS valid_orders,
                ROUND(COALESCE(SUM(CASE WHEN o.order_status NOT IN ('CANCELLED', 'RETURNED') THEN o.order_amount END), 0), 2) AS city_revenue
            FROM Customers c
            LEFT JOIN Orders o ON c.customer_id = o.customer_id
            GROUP BY c.city
            ORDER BY city_revenue DESC
        """,
        "16_Low_Stock_High_Sales": """
            SELECT
                p.product_id,
                p.product_name,
                p.category,
                p.stock_quantity,
                COALESCE(SUM(oi.quantity), 0) AS total_units_sold,
                ROUND(COALESCE(SUM(oi.line_total), 0), 2) AS total_revenue
            FROM Products p
            INNER JOIN Order_Items oi ON p.product_id = oi.product_id
            INNER JOIN Orders o ON oi.order_id = o.order_id
            WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
              AND p.stock_quantity <= 20
            GROUP BY p.product_id, p.product_name, p.category, p.stock_quantity
            ORDER BY total_units_sold DESC, p.stock_quantity ASC
        """,
        "17_Repeat_Customers": """
            SELECT
                c.customer_id,
                c.customer_name,
                c.city,
                COUNT(DISTINCT o.order_id) AS order_count,
                MIN(o.order_date) AS first_order_date,
                MAX(o.order_date) AS latest_order_date,
                ROUND(SUM(o.order_amount), 2) AS lifetime_spend
            FROM Customers c
            INNER JOIN Orders o ON c.customer_id = o.customer_id
            WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
            GROUP BY c.customer_id, c.customer_name, c.city
            HAVING COUNT(DISTINCT o.order_id) >= 2
            ORDER BY order_count DESC, lifetime_spend DESC
        """,
        "18_Payment_Mismatches": """
            SELECT
                o.order_id,
                o.source_system,
                o.order_date,
                o.order_amount AS expected_order_amount,
                pm.payment_id,
                pm.payment_amount AS actual_payment_amount,
                ROUND(pm.payment_amount - o.order_amount, 2) AS variance_amount,
                pm.payment_method,
                pm.payment_status
            FROM Orders o
            INNER JOIN Payments pm ON o.order_id = pm.order_id
            WHERE pm.payment_status = 'SUCCESS'
              AND ABS(pm.payment_amount - o.order_amount) > 0.01
            ORDER BY ABS(pm.payment_amount - o.order_amount) DESC
        """,
    }


def generate_static_charts(results: dict[str, pd.DataFrame]) -> None:
    """Create executive Matplotlib/Seaborn PNG charts for README & presentations."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", palette="deep")

    # 1. Monthly Revenue Trend (Website vs Mobile)
    monthly = results["09_Monthly_Revenue"]
    if not monthly.empty:
        fig, ax = plt.subplots(figsize=(11, 5))
        ax.plot(monthly["revenue_month"], monthly["website_revenue"] / 1e5, marker="o", label="Website (₹ Lakhs)", color="#1B365D", linewidth=2.2)
        ax.plot(monthly["revenue_month"], monthly["mobile_revenue"] / 1e5, marker="s", label="Mobile App (₹ Lakhs)", color="#00A896", linewidth=2.2)
        ax.set_title("ShopSphere Monthly Revenue Trend: Website vs Mobile", fontsize=13, fontweight="bold")
        ax.set_xlabel("Month")
        ax.set_ylabel("Revenue (₹ Lakhs)")
        plt.xticks(rotation=45, ha="right")
        ax.legend()
        plt.tight_layout()
        fig.savefig(CHARTS_DIR / "monthly_revenue_trend.png", dpi=150)
        plt.close(fig)

    # 2. Sales by Category
    cat_df = results["05_Sales_By_Category"]
    if not cat_df.empty:
        fig, ax = plt.subplots(figsize=(9, 5))
        sns.barplot(data=cat_df, y="category", x=cat_df["category_revenue"] / 1e5, color="#2E6F9E", ax=ax)
        ax.set_title("Net Valid Revenue by Product Category (₹ Lakhs)", fontsize=13, fontweight="bold")
        ax.set_xlabel("Revenue (₹ Lakhs)")
        ax.set_ylabel("")
        plt.tight_layout()
        fig.savefig(CHARTS_DIR / "sales_by_category.png", dpi=150)
        plt.close(fig)

    # 3. City-wise Sales Top 10
    city_df = results["15_City_Sales_Summary"].head(10)
    if not city_df.empty:
        fig, ax = plt.subplots(figsize=(9, 5))
        sns.barplot(data=city_df, y="city", x=city_df["city_revenue"] / 1e5, color="#00A896", ax=ax)
        ax.set_title("Top 10 Indian Cities by Revenue (₹ Lakhs)", fontsize=13, fontweight="bold")
        ax.set_xlabel("Revenue (₹ Lakhs)")
        ax.set_ylabel("")
        plt.tight_layout()
        fig.savefig(CHARTS_DIR / "city_sales_top10.png", dpi=150)
        plt.close(fig)


def run_business_analysis(prefer_backend: Optional[str] = None) -> dict[str, pd.DataFrame]:
    """Execute all 18 SQL queries and export Excel workbook & executive charts."""
    print("=" * 72)
    print("STAGE 05 – BUSINESS DATA ANALYSIS (18 SQL QUERIES)")
    print("=" * 72)

    engine, backend = get_db_engine(prefer_backend=prefer_backend)
    print(f"[CONNECTED] Running SQL analytics against: {backend.upper()}")

    queries = build_queries(backend)
    results: dict[str, pd.DataFrame] = {}

    with engine.connect() as conn:
        for name, sql in queries.items():
            df = pd.read_sql(text(sql), conn)
            results[name] = df

    engine.dispose()

    # Add delivered vs returned percentage cleanly
    dvr = results["14_Delivered_vs_Returned"].copy()
    if not dvr.empty and dvr["order_count"].sum() > 0:
        dvr["pct_of_subset"] = (100.0 * dvr["order_count"] / dvr["order_count"].sum()).round(2)
        results["14_Delivered_vs_Returned"] = dvr

    # Build consolidated Executive KPI sheet
    rev = results["04_Total_Revenue"].iloc[0]
    web_cnt = int(results["01_Website_Orders"].iloc[0, 0])
    mob_cnt = int(results["02_Mobile_Orders"].iloc[0, 0])
    kpi_df = pd.DataFrame([
        {"Metric": "Website Orders", "Value": f"{web_cnt:,}"},
        {"Metric": "Mobile App Orders", "Value": f"{mob_cnt:,}"},
        {"Metric": "Total Unified Orders", "Value": f"{int(rev['total_orders']):,}"},
        {"Metric": "Gross Order Value (INR)", "Value": f"₹{float(rev['gross_order_value']):,.2f}"},
        {"Metric": "Net Valid Revenue (excl. Cancelled/Returned)", "Value": f"₹{float(rev['net_valid_revenue']):,.2f}"},
        {"Metric": "Average Order Value (INR)", "Value": f"₹{float(rev['avg_order_value']):,.2f}"},
        {"Metric": "Failed Payment Records", "Value": f"{len(results['11_Failed_Payments']):,}"},
        {"Metric": "Cancelled Orders", "Value": f"{len(results['12_Cancelled_Orders']):,}"},
        {"Metric": "Orders Pending Delivery", "Value": f"{len(results['13_Pending_Delivery']):,}"},
        {"Metric": "Low-Stock High-Sales SKUs (<=20 stock)", "Value": f"{len(results['16_Low_Stock_High_Sales']):,}"},
        {"Metric": "Repeat Customers (>=2 valid orders)", "Value": f"{len(results['17_Repeat_Customers']):,}"},
        {"Metric": "Orders with Payment Amount Mismatch", "Value": f"{len(results['18_Payment_Mismatches']):,}"},
    ])

    sheets = {"00_Executive_KPIs": kpi_df}
    sheets.update(results)
    write_styled_excel(sheets, config.REPORT_FILES["business_analysis_xlsx"])
    generate_static_charts(results)

    print("\nExecutive KPI Highlights:")
    print(kpi_df.to_string(index=False))
    print(f"\n[SAVED] {config.REPORT_FILES['business_analysis_xlsx']}")
    print(f"[SAVED] Executive PNG charts -> {CHARTS_DIR}")

    return results


if __name__ == "__main__":
    run_business_analysis()
