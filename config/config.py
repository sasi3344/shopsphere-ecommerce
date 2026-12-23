"""Central configuration and path management for ShopSphere Data Integration Platform."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
REJECTED_DATA_DIR = PROCESSED_DATA_DIR / "rejected"
REPORTS_DIR = BASE_DIR / "reports"
SQL_DIR = BASE_DIR / "sql"

# Ensure required directories exist
for _dir in (RAW_DATA_DIR, PROCESSED_DATA_DIR, REJECTED_DATA_DIR, REPORTS_DIR, SQL_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Raw input CSV files
RAW_FILES = {
    "website_orders": RAW_DATA_DIR / "website_orders.csv",
    "mobile_orders": RAW_DATA_DIR / "mobile_orders.csv",
    "customers": RAW_DATA_DIR / "customers.csv",
    "products": RAW_DATA_DIR / "products.csv",
    "payments": RAW_DATA_DIR / "payments.csv",
    "deliveries": RAW_DATA_DIR / "deliveries.csv",
    # Reference cross-walk supplied by mobile engineering team (maps mobile item_code -> central product_id)
    "mobile_item_catalog": RAW_DATA_DIR / "mobile_item_catalog.csv",
}

# Processed output CSV files
PROCESSED_FILES = {
    "unified_orders": PROCESSED_DATA_DIR / "unified_orders.csv",
    "product_mapping": PROCESSED_DATA_DIR / "product_mapping.csv",
    "customer_mapping": PROCESSED_DATA_DIR / "customer_mapping.csv",
    "cleaned_orders": PROCESSED_DATA_DIR / "cleaned_orders.csv",
    "cleaned_order_items": PROCESSED_DATA_DIR / "cleaned_order_items.csv",
    "cleaned_customers": PROCESSED_DATA_DIR / "cleaned_customers.csv",
    "cleaned_products": PROCESSED_DATA_DIR / "cleaned_products.csv",
    "cleaned_payments": PROCESSED_DATA_DIR / "cleaned_payments.csv",
    "cleaned_deliveries": PROCESSED_DATA_DIR / "cleaned_deliveries.csv",
}

# Report output files
REPORT_FILES = {
    "profiling_xlsx": REPORTS_DIR / "source_data_profiling_report.xlsx",
    "profiling_csv": REPORTS_DIR / "source_data_profiling_report.csv",
    "mapping_xlsx": REPORTS_DIR / "data_mapping_report.xlsx",
    "data_quality_xlsx": REPORTS_DIR / "data_quality_report.xlsx",
    "business_analysis_xlsx": REPORTS_DIR / "business_analysis_report.xlsx",
    "reconciliation_xlsx": REPORTS_DIR / "order_reconciliation_report.xlsx",
    "reconciliation_csv": REPORTS_DIR / "order_reconciliation_report.csv",
}

# Database settings (read from environment; never hardcode secrets)
DB_BACKEND = os.getenv("DB_BACKEND", "auto").strip().lower()  # auto | mysql | sqlite
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "ShopSphere_Ecommerce_DB")

_sqlite_env = os.getenv("SQLITE_DB_PATH", "data/processed/shopsphere_ecommerce.db")
SQLITE_DB_PATH = Path(_sqlite_env) if Path(_sqlite_env).is_absolute() else BASE_DIR / _sqlite_env

# Reproducible random seed
RANDOM_SEED = 42

# Business tolerance for payment reconciliation (in INR)
PAYMENT_TOLERANCE_INR = 0.01

# Standardized status vocabularies
ORDER_STATUS_MAP = {
    "placed": "PLACED",
    "new": "PLACED",
    "order placed": "PLACED",
    "pending": "PENDING",
    "confirmed": "CONFIRMED",
    "order confirmed": "CONFIRMED",
    "processing": "PROCESSING",
    "packed": "PROCESSING",
    "in progress": "PROCESSING",
    "shipped": "SHIPPED",
    "dispatched": "SHIPPED",
    "in transit": "SHIPPED",
    "out for delivery": "SHIPPED",
    "delivered": "DELIVERED",
    "completed": "DELIVERED",
    "done": "DELIVERED",
    "cancelled": "CANCELLED",
    "canceled": "CANCELLED",
    "cancel": "CANCELLED",
    "returned": "RETURNED",
    "return completed": "RETURNED",
    "refunded": "RETURNED",
}

PAYMENT_STATUS_MAP = {
    "success": "SUCCESS",
    "successful": "SUCCESS",
    "paid": "SUCCESS",
    "completed": "SUCCESS",
    "captured": "SUCCESS",
    "failed": "FAILED",
    "failure": "FAILED",
    "declined": "FAILED",
    "error": "FAILED",
    "pending": "PENDING",
    "initiated": "PENDING",
    "processing": "PENDING",
    "refunded": "REFUNDED",
    "reversed": "REFUNDED",
}

DELIVERY_STATUS_MAP = {
    "delivered": "DELIVERED",
    "completed": "DELIVERED",
    "in transit": "IN_TRANSIT",
    "shipped": "IN_TRANSIT",
    "dispatched": "DISPATCHED",
    "out for delivery": "OUT_FOR_DELIVERY",
    "pending": "PENDING",
    "awaiting pickup": "PENDING",
    "returned": "RETURNED",
    "rto": "RETURNED",
    "return to origin": "RETURNED",
    "failed": "FAILED",
    "delivery failed": "FAILED",
    "cancelled": "CANCELLED",
    "canceled": "CANCELLED",
}

PAYMENT_METHOD_MAP = {
    "upi": "UPI",
    "gpay": "UPI",
    "phonepe": "UPI",
    "paytm upi": "UPI",
    "credit card": "Credit Card",
    "cc": "Credit Card",
    "debit card": "Debit Card",
    "dc": "Debit Card",
    "net banking": "Net Banking",
    "netbanking": "Net Banking",
    "cod": "Cash on Delivery",
    "cash on delivery": "Cash on Delivery",
    "wallet": "Wallet",
    "emi": "EMI",
}

VALID_ORDER_STATUSES = {
    "PLACED", "PENDING", "CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED", "CANCELLED", "RETURNED"
}
