"""Stage 03 – Data Cleaning and Transformation.

Cleans, validates, deduplicates, and standardizes all six entities while strictly
preserving rejected/quarantined records separately (never silently deleting data).
Does NOT alter financial transaction amounts; flags anomalies for reconciliation.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import config
from src.utils import (
    clean_numeric,
    extract_order_ref_key,
    is_valid_email,
    normalize_mobile,
    parse_flexible_date,
    standardize_status,
    write_styled_excel,
)


def clean_customers(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean and deduplicate Customer Master records."""
    df = df_raw.copy()
    df["customer_id"] = df["customer_id"].astype(str).str.strip().str.upper()
    df["customer_name"] = df["customer_name"].fillna("Unknown Customer").astype(str).str.strip().str.title()
    df["email"] = df["email"].fillna("").astype(str).str.strip().str.lower()
    df["email_valid"] = df["email"].apply(is_valid_email)
    df["mobile_raw"] = df["mobile_number"].astype(str)
    df["mobile_number"] = df["mobile_number"].apply(normalize_mobile)
    df["mobile_valid"] = df["mobile_number"].notna()
    df["city"] = df["city"].fillna("").astype(str).str.strip().replace("", "Unknown").str.title()
    df["registration_date"] = df["registration_date"].apply(parse_flexible_date)

    # Separate duplicate customer_id rows
    is_dup = df.duplicated(subset=["customer_id"], keep="first")
    rejected = df[is_dup].copy()
    rejected["rejection_reason"] = "DUPLICATE_CUSTOMER_ID"

    cleaned = df[~is_dup].copy()
    # Flag records missing valid mobile or email without dropping valid master records
    cleaned["data_quality_flag"] = np.where(
        ~cleaned["mobile_valid"],
        "INVALID_OR_MISSING_MOBILE",
        np.where(~cleaned["email_valid"], "INVALID_OR_MISSING_EMAIL", "VALID"),
    )
    cleaned["source_system"] = "CUSTOMER_MASTER"

    cols = [
        "customer_id",
        "customer_name",
        "email",
        "mobile_number",
        "city",
        "registration_date",
        "mobile_valid",
        "email_valid",
        "data_quality_flag",
        "source_system",
    ]
    return cleaned[cols].reset_index(drop=True), rejected.reset_index(drop=True)


def clean_products(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean and deduplicate Product Master records."""
    df = df_raw.copy()
    df["product_id"] = df["product_id"].astype(str).str.strip().str.upper()
    df["product_name"] = df["product_name"].fillna("Unnamed Product").astype(str).str.strip()
    df["category"] = df["category"].fillna("Uncategorized").astype(str).str.strip()
    df["brand"] = df["brand"].fillna("").astype(str).str.strip().replace("", "Unbranded")
    df["unit_price"] = clean_numeric(df["unit_price"]).round(2)
    df["stock_quantity"] = clean_numeric(df["stock_quantity"]).fillna(0).astype(int)

    is_dup = df.duplicated(subset=["product_id"], keep="first")
    is_bad_price = df["unit_price"].isna() | (df["unit_price"] <= 0)
    is_bad_stock = df["stock_quantity"] < 0

    rejected_mask = is_dup | is_bad_price | is_bad_stock
    rejected = df[rejected_mask].copy()
    reasons = []
    for dup, bp, bs in zip(is_dup[rejected_mask], is_bad_price[rejected_mask], is_bad_stock[rejected_mask]):
        parts = []
        if dup:
            parts.append("DUPLICATE_PRODUCT_ID")
        if bp:
            parts.append("INVALID_UNIT_PRICE")
        if bs:
            parts.append("NEGATIVE_STOCK_QUANTITY")
        reasons.append("; ".join(parts))
    rejected["rejection_reason"] = reasons

    cleaned = df[~rejected_mask].copy()
    cleaned["source_system"] = "PRODUCT_MASTER"
    cols = [
        "product_id",
        "product_name",
        "category",
        "brand",
        "unit_price",
        "stock_quantity",
        "source_system",
    ]
    return cleaned[cols].reset_index(drop=True), rejected.reset_index(drop=True)


def clean_orders(
    df_unified: pd.DataFrame,
    valid_customer_ids: set[str],
    valid_product_ids: set[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Clean unified orders; separate rejected rows; output Order header & Order_Items."""
    df = df_unified.copy()
    df["order_id"] = df["order_id"].astype(str).str.strip()
    df["source_system"] = df["source_system"].astype(str).str.strip().str.upper()
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce").round(2)
    df["order_date"] = df["order_date"].where(df["order_date"].notna() & (df["order_date"].astype(str) != ""), None)
    df["customer_id"] = df["customer_id"].where(df["customer_id"].notna() & (df["customer_id"].astype(str) != ""), None)
    df["product_id"] = df["product_id"].where(df["product_id"].notna() & (df["product_id"].astype(str) != ""), None)

    # Identify row-level rejection rules
    is_dup = df.duplicated(subset=["order_id"], keep="first")
    is_missing_order_id = df["order_id"].isna() | (df["order_id"] == "") | (df["order_id"].str.lower() == "nan")
    is_missing_cust = df["customer_id"].isna() | ~df["customer_id"].isin(valid_customer_ids)
    is_invalid_prod = df["product_id"].isna() | ~df["product_id"].isin(valid_product_ids)
    is_bad_date = df["order_date"].isna()
    is_bad_qty = df["quantity"].isna() | (df["quantity"] <= 0)
    is_bad_price = df["unit_price"].isna() | (df["unit_price"] <= 0)

    rejected_mask = (
        is_dup | is_missing_order_id | is_missing_cust | is_invalid_prod | is_bad_date | is_bad_qty | is_bad_price
    )

    rejected = df[rejected_mask].copy()
    reasons = []
    for dup, moi, mc, ip, bd, bq, bp in zip(
        is_dup[rejected_mask],
        is_missing_order_id[rejected_mask],
        is_missing_cust[rejected_mask],
        is_invalid_prod[rejected_mask],
        is_bad_date[rejected_mask],
        is_bad_qty[rejected_mask],
        is_bad_price[rejected_mask],
    ):
        parts = []
        if dup:
            parts.append("DUPLICATE_ORDER_ID")
        if moi:
            parts.append("MISSING_ORDER_ID")
        if mc:
            parts.append("MISSING_OR_UNMATCHED_CUSTOMER_REF")
        if ip:
            parts.append("INVALID_PRODUCT_REF")
        if bd:
            parts.append("INVALID_OR_MISSING_ORDER_DATE")
        if bq:
            parts.append("INVALID_QUANTITY")
        if bp:
            parts.append("INVALID_UNIT_PRICE")
        reasons.append("; ".join(parts))
    rejected["rejection_reason"] = reasons

    valid = df[~rejected_mask].copy()
    valid["quantity"] = valid["quantity"].astype(int)
    valid["order_amount"] = (valid["quantity"] * valid["unit_price"]).round(2)

    # Order header table
    orders_cols = [
        "order_id",
        "source_system",
        "source_order_id",
        "customer_id",
        "order_date",
        "order_amount",
        "order_status",
        "order_status_raw",
    ]
    cleaned_orders = valid[orders_cols].reset_index(drop=True)

    # Normalized Order_Items table
    cleaned_items = valid[[
        "order_id",
        "product_id",
        "source_product_code",
        "quantity",
        "unit_price",
        "order_amount",
    ]].copy()
    cleaned_items.rename(columns={"order_amount": "line_total"}, inplace=True)
    cleaned_items.insert(0, "order_item_id", [f"OITEM{i:06d}" for i in range(1, len(cleaned_items) + 1)])

    return cleaned_orders, cleaned_items.reset_index(drop=True), rejected.reset_index(drop=True)


def clean_payments(
    df_raw: pd.DataFrame,
    cleaned_orders: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean payments, deduplicate by payment_id, flag mismatches & orphans (no silent edits)."""
    df = df_raw.copy()
    df["payment_id"] = df["payment_id"].astype(str).str.strip().str.upper()
    df["order_reference_raw"] = df["order_reference"].fillna("").astype(str).str.strip()
    df["order_id"] = df["order_reference_raw"].apply(extract_order_ref_key)
    df["payment_date"] = df["payment_date"].apply(parse_flexible_date)
    df["payment_method_raw"] = df["payment_method"].astype(str)
    df["payment_method"] = df["payment_method"].apply(lambda m: standardize_status(m, config.PAYMENT_METHOD_MAP, "Other"))
    df["payment_amount"] = clean_numeric(df["payment_amount"]).round(2)
    df["payment_status_raw"] = df["payment_status"].astype(str)
    df["payment_status"] = df["payment_status"].apply(lambda s: standardize_status(s, config.PAYMENT_STATUS_MAP))

    is_dup = df.duplicated(subset=["payment_id"], keep="first")
    is_bad_amt = df["payment_amount"].isna() | (df["payment_amount"] < 0)

    rejected_mask = is_dup | is_bad_amt
    rejected = df[rejected_mask].copy()
    rejected["rejection_reason"] = np.where(is_dup[rejected_mask], "DUPLICATE_PAYMENT_ID", "INVALID_PAYMENT_AMOUNT")

    cleaned = df[~rejected_mask].copy()

    # Cross-check against cleaned orders without modifying payment_amount
    order_amt_map = cleaned_orders.set_index("order_id")["order_amount"].to_dict()
    cleaned["is_orphan_payment"] = ~cleaned["order_id"].isin(order_amt_map)
    cleaned["expected_order_amount"] = cleaned["order_id"].map(order_amt_map)
    cleaned["amount_diff"] = np.where(
        ~cleaned["is_orphan_payment"],
        (cleaned["payment_amount"] - cleaned["expected_order_amount"]).round(2),
        np.nan,
    )
    cleaned["payment_validation_flag"] = np.where(
        cleaned["is_orphan_payment"],
        "ORPHAN_PAYMENT_NO_ORDER",
        np.where(
            (cleaned["payment_status"] == "SUCCESS")
            & (cleaned["amount_diff"].abs() > config.PAYMENT_TOLERANCE_INR),
            "AMOUNT_MISMATCH",
            "OK",
        ),
    )

    cols = [
        "payment_id",
        "order_id",
        "order_reference_raw",
        "payment_date",
        "payment_method",
        "payment_amount",
        "payment_status",
        "expected_order_amount",
        "amount_diff",
        "is_orphan_payment",
        "payment_validation_flag",
    ]
    return cleaned[cols].reset_index(drop=True), rejected.reset_index(drop=True)


def clean_deliveries(
    df_raw: pd.DataFrame,
    cleaned_orders: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean deliveries, deduplicate by delivery_id, flag orphans and date issues."""
    df = df_raw.copy()
    df["delivery_id"] = df["delivery_id"].astype(str).str.strip().str.upper()
    df["order_reference_raw"] = df["order_reference"].fillna("").astype(str).str.strip()
    df["order_id"] = df["order_reference_raw"].apply(extract_order_ref_key)
    df["courier_partner"] = df["courier_partner"].fillna("Unknown Courier").astype(str).str.strip()
    df["dispatch_date"] = df["dispatch_date"].apply(parse_flexible_date)
    df["delivery_date"] = df["delivery_date"].apply(parse_flexible_date)
    df["delivery_status_raw"] = df["delivery_status"].astype(str)
    df["delivery_status"] = df["delivery_status"].apply(lambda s: standardize_status(s, config.DELIVERY_STATUS_MAP))

    is_dup = df.duplicated(subset=["delivery_id"], keep="first")
    rejected = df[is_dup].copy()
    rejected["rejection_reason"] = "DUPLICATE_DELIVERY_ID"

    cleaned = df[~is_dup].copy()
    valid_order_ids = set(cleaned_orders["order_id"])
    cleaned["is_orphan_delivery"] = ~cleaned["order_id"].isin(valid_order_ids)

    cols = [
        "delivery_id",
        "order_id",
        "order_reference_raw",
        "courier_partner",
        "dispatch_date",
        "delivery_date",
        "delivery_status",
        "is_orphan_delivery",
    ]
    return cleaned[cols].reset_index(drop=True), rejected.reset_index(drop=True)


def run_cleaning() -> dict[str, pd.DataFrame]:
    """Execute Stage 03 cleaning pipeline and write cleaned/rejected artifacts & report."""
    print("=" * 72)
    print("STAGE 03 – DATA CLEANING & TRANSFORMATION")
    print("=" * 72)

    raw_customers = pd.read_csv(config.RAW_FILES["customers"], dtype=str)
    raw_products = pd.read_csv(config.RAW_FILES["products"], dtype=str)
    raw_payments = pd.read_csv(config.RAW_FILES["payments"], dtype=str)
    raw_deliveries = pd.read_csv(config.RAW_FILES["deliveries"], dtype=str)
    unified_orders = pd.read_csv(config.PROCESSED_FILES["unified_orders"])

    c_customers, r_customers = clean_customers(raw_customers)
    c_products, r_products = clean_products(raw_products)

    valid_cids = set(c_customers["customer_id"])
    valid_pids = set(c_products["product_id"])
    c_orders, c_items, r_orders = clean_orders(unified_orders, valid_cids, valid_pids)

    c_payments, r_payments = clean_payments(raw_payments, c_orders)
    c_deliveries, r_deliveries = clean_deliveries(raw_deliveries, c_orders)

    # Enrich order completeness indicators (without altering raw statuses)
    paid_oids = set(c_payments.loc[~c_payments["is_orphan_payment"], "order_id"])
    del_oids = set(c_deliveries.loc[~c_deliveries["is_orphan_delivery"], "order_id"])
    c_orders["has_payment"] = c_orders["order_id"].isin(paid_oids)
    c_orders["has_delivery"] = c_orders["order_id"].isin(del_oids)

    # Save cleaned outputs
    c_customers.to_csv(config.PROCESSED_FILES["cleaned_customers"], index=False)
    c_products.to_csv(config.PROCESSED_FILES["cleaned_products"], index=False)
    c_orders.to_csv(config.PROCESSED_FILES["cleaned_orders"], index=False)
    c_items.to_csv(config.PROCESSED_FILES["cleaned_order_items"], index=False)
    c_payments.to_csv(config.PROCESSED_FILES["cleaned_payments"], index=False)
    c_deliveries.to_csv(config.PROCESSED_FILES["cleaned_deliveries"], index=False)

    # Save quarantined/rejected records separately (never silently delete!)
    r_customers.to_csv(config.REJECTED_DATA_DIR / "rejected_customers.csv", index=False)
    r_products.to_csv(config.REJECTED_DATA_DIR / "rejected_products.csv", index=False)
    r_orders.to_csv(config.REJECTED_DATA_DIR / "rejected_orders.csv", index=False)
    r_payments.to_csv(config.REJECTED_DATA_DIR / "rejected_payments.csv", index=False)
    r_deliveries.to_csv(config.REJECTED_DATA_DIR / "rejected_deliveries.csv", index=False)

    # Data quality summary table
    dq_summary = pd.DataFrame([
        {
            "entity": "Customers",
            "input_rows": len(raw_customers),
            "cleaned_rows": len(c_customers),
            "rejected_rows": len(r_customers),
            "acceptance_rate_pct": round(100.0 * len(c_customers) / len(raw_customers), 2),
        },
        {
            "entity": "Products",
            "input_rows": len(raw_products),
            "cleaned_rows": len(c_products),
            "rejected_rows": len(r_products),
            "acceptance_rate_pct": round(100.0 * len(c_products) / len(raw_products), 2),
        },
        {
            "entity": "Orders (Unified)",
            "input_rows": len(unified_orders),
            "cleaned_rows": len(c_orders),
            "rejected_rows": len(r_orders),
            "acceptance_rate_pct": round(100.0 * len(c_orders) / len(unified_orders), 2),
        },
        {
            "entity": "Payments",
            "input_rows": len(raw_payments),
            "cleaned_rows": len(c_payments),
            "rejected_rows": len(r_payments),
            "acceptance_rate_pct": round(100.0 * len(c_payments) / len(raw_payments), 2),
        },
        {
            "entity": "Deliveries",
            "input_rows": len(raw_deliveries),
            "cleaned_rows": len(c_deliveries),
            "rejected_rows": len(r_deliveries),
            "acceptance_rate_pct": round(100.0 * len(c_deliveries) / len(raw_deliveries), 2),
        },
    ])

    order_rej_breakdown = (
        r_orders["rejection_reason"]
        .value_counts()
        .reset_index()
    )
    order_rej_breakdown.columns = ["rejection_reason", "record_count"]

    anomaly_flags = pd.DataFrame([
        {"check": "Orders without payment record", "count": int((~c_orders["has_payment"]).sum())},
        {"check": "Orders without delivery record", "count": int((~c_orders["has_delivery"]).sum())},
        {"check": "Orphan payments (no matching order)", "count": int(c_payments["is_orphan_payment"].sum())},
        {"check": "Orphan deliveries (no matching order)", "count": int(c_deliveries["is_orphan_delivery"].sum())},
        {"check": "Successful payments with amount mismatch", "count": int((c_payments["payment_validation_flag"] == "AMOUNT_MISMATCH").sum())},
        {"check": "Customers with invalid/missing mobile", "count": int((~c_customers["mobile_valid"]).sum())},
        {"check": "Customers with invalid/missing email", "count": int((~c_customers["email_valid"]).sum())},
    ])

    write_styled_excel(
        {
            "DQ_Summary": dq_summary,
            "Anomaly_Flags": anomaly_flags,
            "Order_Rejections": order_rej_breakdown,
            "Rejected_Orders_Sample": r_orders.head(500),
            "Rejected_Payments": r_payments.head(500),
            "Rejected_Customers": r_customers.head(500),
            "Rejected_Products": r_products.head(500),
            "Rejected_Deliveries": r_deliveries.head(500),
        },
        config.REPORT_FILES["data_quality_xlsx"],
    )

    print("\nData Quality Summary:")
    print(dq_summary.to_string(index=False))
    print("\nKey Anomaly Flags:")
    print(anomaly_flags.to_string(index=False))
    print(f"\n[SAVED] Cleaned CSVs -> {config.PROCESSED_DATA_DIR}")
    print(f"[SAVED] Rejected CSVs -> {config.REJECTED_DATA_DIR}")
    print(f"[SAVED] {config.REPORT_FILES['data_quality_xlsx']}")

    return {
        "customers": c_customers,
        "products": c_products,
        "orders": c_orders,
        "order_items": c_items,
        "payments": c_payments,
        "deliveries": c_deliveries,
        "rejected_orders": r_orders,
        "dq_summary": dq_summary,
    }


if __name__ == "__main__":
    run_cleaning()
