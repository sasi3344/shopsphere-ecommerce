"""Stage 01 – Source Data Discovery & Profiling.

Loads all six core CSV source datasets (plus the mobile item catalog cross-walk),
profiles row counts, schemas, missing values, duplicates, unique keys, and compares
website vs. mobile order structures. Exports Excel and CSV profiling reports.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import config
from src.utils import write_styled_excel


BUSINESS_KEY_MAP = {
    "website_orders": ("website_order_id", "customer_id, product_id"),
    "mobile_orders": ("mobile_order_id", "customer_mobile, item_code"),
    "customers": ("customer_id", "mobile_number (normalized), email"),
    "products": ("product_id", "category, brand"),
    "payments": ("payment_id", "order_reference"),
    "deliveries": ("delivery_id", "order_reference"),
    "mobile_item_catalog": ("item_code", "product_id"),
}


def load_raw_datasets() -> dict[str, pd.DataFrame]:
    """Load all raw CSV files as strings where needed to inspect raw formats accurately."""
    datasets: dict[str, pd.DataFrame] = {}
    for name, path in config.RAW_FILES.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing raw dataset: {path}. Run src/generate_datasets.py first.")
        datasets[name] = pd.read_csv(path, dtype=str, keep_default_na=True)
    return datasets


def run_profiling() -> dict[str, pd.DataFrame]:
    """Execute Stage 01 profiling and export reports."""
    print("=" * 72)
    print("STAGE 01 – SOURCE DATA DISCOVERY & PROFILING")
    print("=" * 72)

    datasets = load_raw_datasets()

    overview_rows = []
    column_profile_rows = []
    dup_summary_rows = []

    for name, df in datasets.items():
        pk, fk_info = BUSINESS_KEY_MAP.get(name, ("N/A", "N/A"))
        exact_dups = int(df.duplicated().sum())
        pk_dups = int(df.duplicated(subset=[pk]).sum()) if pk in df.columns else 0
        total_missing = int(df.isna().sum().sum())
        total_cells = df.shape[0] * df.shape[1]
        completeness_pct = round(100.0 * (1 - total_missing / total_cells), 2) if total_cells else 100.0

        overview_rows.append({
            "dataset_name": name,
            "file_name": config.RAW_FILES[name].name,
            "row_count": len(df),
            "column_count": df.shape[1],
            "exact_duplicate_rows": exact_dups,
            "primary_key_column": pk,
            "primary_key_duplicates": pk_dups,
            "foreign_or_business_keys": fk_info,
            "total_missing_cells": total_missing,
            "completeness_pct": completeness_pct,
        })

        dup_summary_rows.append({
            "dataset_name": name,
            "primary_key": pk,
            "total_rows": len(df),
            "unique_pk_count": df[pk].nunique(dropna=True) if pk in df.columns else 0,
            "duplicate_pk_rows": pk_dups,
            "exact_duplicate_rows": exact_dups,
        })

        for col in df.columns:
            series = df[col]
            missing_cnt = int(series.isna().sum())
            missing_pct = round(100.0 * missing_cnt / len(df), 2) if len(df) else 0.0
            unique_cnt = int(series.nunique(dropna=True))
            inferred = str(pd.read_csv(config.RAW_FILES[name], nrows=200)[col].dtype)
            sample_vals = ", ".join(series.dropna().astype(str).unique()[:4])

            column_profile_rows.append({
                "dataset_name": name,
                "column_name": col,
                "inferred_dtype": inferred,
                "non_null_count": int(series.notna().sum()),
                "missing_count": missing_cnt,
                "missing_pct": missing_pct,
                "unique_count": unique_cnt,
                "sample_values": sample_vals[:120],
            })

    # Compare website vs mobile order structures explicitly
    schema_comparison_rows = [
        ("Order Identifier", "website_order_id", "mobile_order_id", "order_id (ORD-WEB-*/ORD-MOB-*)", "Prefix standardization + preserve source ID"),
        ("Customer Reference", "customer_id", "customer_mobile", "customer_id", "Join mobile_number normalized to 10 digits"),
        ("Product Reference", "product_id", "item_code", "product_id", "Cross-walk mobile item_code -> PRODxxx"),
        ("Order Date", "order_date", "purchase_date", "order_date (YYYY-MM-DD)", "Parse mixed date formats"),
        ("Quantity", "quantity", "item_quantity", "quantity (INT)", "Numeric coercion & positivity check"),
        ("Unit Price", "unit_price", "selling_price", "unit_price (DECIMAL)", "Numeric coercion & positivity check"),
        ("Order Status", "order_status", "status", "order_status", "Standardize casing & synonyms"),
        ("Source System", "(implicit WEBSITE)", "(implicit MOBILE)", "source_system", "Explicit lineage column"),
    ]
    df_schema_cmp = pd.DataFrame(
        schema_comparison_rows,
        columns=[
            "business_attribute",
            "website_orders_column",
            "mobile_orders_column",
            "unified_target_column",
            "mapping_transformation_rule",
        ],
    )

    # Common business keys matrix
    df_keys = pd.DataFrame([
        {"business_entity": "Order", "source_keys": "website_order_id, mobile_order_id, payments.order_reference, deliveries.order_reference", "canonical_key": "order_id", "notes": "Normalizes WEB/MOB prefixes to ORD-WEB-/ORD-MOB-"},
        {"business_entity": "Customer", "source_keys": "customers.customer_id, website_orders.customer_id, mobile_orders.customer_mobile", "canonical_key": "customer_id", "notes": "Matches mobile orders via verified 10-digit mobile number (never name alone)"},
        {"business_entity": "Product", "source_keys": "products.product_id, website_orders.product_id, mobile_orders.item_code", "canonical_key": "product_id", "notes": "Maps mobile item_code via mobile_item_catalog cross-walk"},
        {"business_entity": "Payment", "source_keys": "payments.payment_id", "canonical_key": "payment_id", "notes": "Links to Orders via normalized order_reference"},
        {"business_entity": "Delivery", "source_keys": "deliveries.delivery_id", "canonical_key": "delivery_id", "notes": "Links to Orders via normalized order_reference"},
    ])

    df_overview = pd.DataFrame(overview_rows)
    df_col_profile = pd.DataFrame(column_profile_rows)
    df_dups = pd.DataFrame(dup_summary_rows)

    # Print console summary
    print("\nDataset Summary:")
    print(df_overview[["dataset_name", "row_count", "column_count", "exact_duplicate_rows", "primary_key_duplicates", "completeness_pct"]].to_string(index=False))

    print("\nWebsite vs Mobile Order Structure Comparison:")
    print(df_schema_cmp[["business_attribute", "website_orders_column", "mobile_orders_column", "unified_target_column"]].to_string(index=False))

    # Write Excel & CSV deliverables
    sheets = {
        "Dataset_Overview": df_overview,
        "Column_Profile": df_col_profile,
        "Duplicate_Analysis": df_dups,
        "Schema_Comparison": df_schema_cmp,
        "Common_Business_Keys": df_keys,
    }
    write_styled_excel(sheets, config.REPORT_FILES["profiling_xlsx"])
    df_col_profile.to_csv(config.REPORT_FILES["profiling_csv"], index=False)

    print(f"\n[SAVED] {config.REPORT_FILES['profiling_xlsx']}")
    print(f"[SAVED] {config.REPORT_FILES['profiling_csv']}")

    return sheets


if __name__ == "__main__":
    run_profiling()
