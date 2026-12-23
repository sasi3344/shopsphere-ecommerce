"""Stage 02 – Data Mapping and Integration.

Standardizes and integrates Website Orders and Mobile Orders into a single unified
dataset using verified customer identifiers (never name alone!) and an auditable
product ID cross-walk mapping table. Flags ambiguous or unmatched references for review.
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
    normalize_mobile,
    parse_flexible_date,
    standardize_order_id,
    standardize_status,
    write_styled_excel,
)


def build_product_mapping(df_products: pd.DataFrame, df_catalog: pd.DataFrame) -> pd.DataFrame:
    """Create canonical product mapping linking website product_id and mobile item_code."""
    prod_base = df_products.drop_duplicates(subset=["product_id"], keep="first").copy()
    valid_product_ids = set(prod_base["product_id"].astype(str).str.strip().str.upper())

    catalog = df_catalog.drop_duplicates(subset=["item_code"], keep="first").copy()
    catalog["item_code_norm"] = catalog["item_code"].astype(str).str.strip().str.upper()
    catalog["product_id_norm"] = catalog["product_id"].astype(str).str.strip().str.upper()

    rows = []
    # Website direct mappings (PRODxxx -> PRODxxx)
    for _, r in prod_base.iterrows():
        pid = str(r["product_id"]).strip().upper()
        rows.append({
            "source_system": "WEBSITE",
            "source_product_code": pid,
            "canonical_product_id": pid,
            "product_name": r["product_name"],
            "category": r["category"],
            "mapping_method": "DIRECT_MASTER_ID",
            "mapping_status": "MATCHED",
        })

    # Mobile cross-walk mappings (ITEMxxx -> PRODxxx)
    prod_lookup = prod_base.set_index(prod_base["product_id"].astype(str).str.strip().str.upper())
    for _, r in catalog.iterrows():
        icode = r["item_code_norm"]
        pid = r["product_id_norm"]
        if pid in valid_product_ids:
            pm = prod_lookup.loc[pid]
            rows.append({
                "source_system": "MOBILE",
                "source_product_code": icode,
                "canonical_product_id": pid,
                "product_name": pm["product_name"],
                "category": pm["category"],
                "mapping_method": "MOBILE_ITEM_CATALOG_CROSSWALK",
                "mapping_status": "MATCHED",
            })
        else:
            rows.append({
                "source_system": "MOBILE",
                "source_product_code": icode,
                "canonical_product_id": None,
                "product_name": r.get("sku_description", ""),
                "category": None,
                "mapping_method": "MOBILE_ITEM_CATALOG_CROSSWALK",
                "mapping_status": "INVALID_TARGET_PRODUCT",
            })

    return pd.DataFrame(rows)


def build_customer_mapping(
    df_customers: pd.DataFrame,
    df_mobile_orders: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, tuple[str | None, str]]]:
    """Build verified customer mapping table using normalized mobile numbers (never names alone).

    Returns:
        - DataFrame audit table for customer_mapping.csv
        - lookup dict: normalized_mobile -> (canonical_customer_id | None, match_status)
    """
    cust = df_customers.copy()
    cust["customer_id_norm"] = cust["customer_id"].astype(str).str.strip().str.upper()
    cust["mobile_normalized"] = cust["mobile_number"].apply(normalize_mobile)
    cust["email_norm"] = cust["email"].fillna("").astype(str).str.strip().str.lower()

    # Deduplicate exact duplicate customer_id records before ambiguity detection
    cust_unique = cust.drop_duplicates(subset=["customer_id_norm"], keep="first").copy()

    # Detect mobile numbers shared by multiple DISTINCT customer_ids -> AMBIGUOUS (never auto-merge!)
    mobile_groups = (
        cust_unique[cust_unique["mobile_normalized"].notna()]
        .groupby("mobile_normalized")["customer_id_norm"]
        .unique()
    )

    mobile_lookup: dict[str, tuple[str | None, str]] = {}
    mapping_rows = []

    for mob, cids in mobile_groups.items():
        if len(cids) == 1:
            cid = cids[0]
            mobile_lookup[mob] = (cid, "MATCHED_BY_MOBILE")
            row_info = cust_unique[cust_unique["customer_id_norm"] == cid].iloc[0]
            mapping_rows.append({
                "source_system": "CUSTOMER_MASTER",
                "source_customer_ref": cid,
                "mobile_normalized": mob,
                "email_normalized": row_info["email_norm"],
                "canonical_customer_id": cid,
                "match_method": "VERIFIED_MOBILE_UNIQUE",
                "match_status": "MATCHED",
                "review_note": "",
            })
        else:
            mobile_lookup[mob] = (None, "AMBIGUOUS_MOBILE_MANUAL_REVIEW")
            for cid in cids:
                row_info = cust_unique[cust_unique["customer_id_norm"] == cid].iloc[0]
                mapping_rows.append({
                    "source_system": "CUSTOMER_MASTER",
                    "source_customer_ref": cid,
                    "mobile_normalized": mob,
                    "email_normalized": row_info["email_norm"],
                    "canonical_customer_id": None,
                    "match_method": "SHARED_MOBILE_CONFLICT",
                    "match_status": "AMBIGUOUS_MANUAL_REVIEW",
                    "review_note": f"Mobile shared across IDs: {', '.join(cids)}",
                })

    # Also log mobile numbers appearing in mobile_orders that don't match customer master
    mob_orders_norm = df_mobile_orders["customer_mobile"].apply(normalize_mobile).dropna().unique()
    for mob in mob_orders_norm:
        if mob not in mobile_lookup:
            mapping_rows.append({
                "source_system": "MOBILE",
                "source_customer_ref": mob,
                "mobile_normalized": mob,
                "email_normalized": "",
                "canonical_customer_id": None,
                "match_method": "MOBILE_ORDER_LOOKUP",
                "match_status": "UNMATCHED_CUSTOMER",
                "review_note": "No matching verified customer in Customer Master",
            })

    return pd.DataFrame(mapping_rows), mobile_lookup


def integrate_orders(
    df_web: pd.DataFrame,
    df_mob: pd.DataFrame,
    df_customers: pd.DataFrame,
    df_products: pd.DataFrame,
    df_catalog: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Integrate website & mobile orders into unified schema with full source lineage."""
    product_mapping_df = build_product_mapping(df_products, df_catalog)
    customer_mapping_df, mobile_lookup = build_customer_mapping(df_customers, df_mob)

    valid_customer_ids = set(df_customers["customer_id"].dropna().astype(str).str.strip().str.upper())
    prod_map_lookup = (
        product_mapping_df[product_mapping_df["mapping_status"] == "MATCHED"]
        .set_index(["source_system", "source_product_code"])["canonical_product_id"]
        .to_dict()
    )

    # --- Standardize Website Orders ---
    web = df_web.copy()
    web["source_system"] = "WEBSITE"
    web["source_order_id"] = web["website_order_id"].astype(str).str.strip()
    web["order_id"] = web["source_order_id"].apply(lambda x: standardize_order_id(x, "WEBSITE"))
    web["source_customer_ref"] = web["customer_id"].fillna("").astype(str).str.strip().str.upper()
    web["customer_id"] = web["source_customer_ref"].apply(lambda c: c if c in valid_customer_ids else None)
    web["customer_match_status"] = web["source_customer_ref"].apply(
        lambda c: "MISSING_REF" if not c else ("MATCHED_DIRECT_ID" if c in valid_customer_ids else "UNMATCHED_CUSTOMER")
    )
    web["source_product_code"] = web["product_id"].fillna("").astype(str).str.strip().str.upper()
    web["product_id"] = web["source_product_code"].apply(lambda p: prod_map_lookup.get(("WEBSITE", p)))
    web["product_match_status"] = web["product_id"].apply(lambda p: "MATCHED" if pd.notna(p) else "INVALID_PRODUCT_REF")
    web["order_date_raw"] = web["order_date"].astype(str)
    web["order_date"] = web["order_date"].apply(parse_flexible_date)
    web["quantity"] = clean_numeric(web["quantity"])
    web["unit_price"] = clean_numeric(web["unit_price"])
    web["order_status_raw"] = web["order_status"].astype(str)
    web["order_status"] = web["order_status"].apply(lambda s: standardize_status(s, config.ORDER_STATUS_MAP))

    # --- Standardize Mobile Orders ---
    mob = df_mob.copy()
    mob["source_system"] = "MOBILE"
    mob["source_order_id"] = mob["mobile_order_id"].astype(str).str.strip()
    mob["order_id"] = mob["source_order_id"].apply(lambda x: standardize_order_id(x, "MOBILE"))
    mob["source_customer_ref"] = mob["customer_mobile"].fillna("").astype(str).str.strip()
    mob_norm = mob["customer_mobile"].apply(normalize_mobile)

    matched_cids = []
    match_statuses = []
    for raw_ref, norm_m in zip(mob["source_customer_ref"], mob_norm):
        if not raw_ref:
            matched_cids.append(None)
            match_statuses.append("MISSING_REF")
        elif norm_m is None:
            matched_cids.append(None)
            match_statuses.append("INVALID_MOBILE")
        elif norm_m in mobile_lookup:
            cid, st = mobile_lookup[norm_m]
            matched_cids.append(cid)
            match_statuses.append(st)
        else:
            matched_cids.append(None)
            match_statuses.append("UNMATCHED_CUSTOMER")

    mob["customer_id"] = matched_cids
    mob["customer_match_status"] = match_statuses
    mob["source_product_code"] = mob["item_code"].fillna("").astype(str).str.strip().str.upper()
    mob["product_id"] = mob["source_product_code"].apply(lambda p: prod_map_lookup.get(("MOBILE", p)))
    mob["product_match_status"] = mob["product_id"].apply(lambda p: "MATCHED" if pd.notna(p) else "INVALID_PRODUCT_REF")
    mob["order_date_raw"] = mob["purchase_date"].astype(str)
    mob["order_date"] = mob["purchase_date"].apply(parse_flexible_date)
    mob["quantity"] = clean_numeric(mob["item_quantity"])
    mob["unit_price"] = clean_numeric(mob["selling_price"])
    mob["order_status_raw"] = mob["status"].astype(str)
    mob["order_status"] = mob["status"].apply(lambda s: standardize_status(s, config.ORDER_STATUS_MAP))

    unified_cols = [
        "order_id",
        "source_system",
        "source_order_id",
        "customer_id",
        "source_customer_ref",
        "customer_match_status",
        "product_id",
        "source_product_code",
        "product_match_status",
        "order_date",
        "order_date_raw",
        "quantity",
        "unit_price",
        "order_amount",
        "order_status",
        "order_status_raw",
    ]

    for frame in (web, mob):
        frame["order_amount"] = np.where(
            frame["quantity"].notna() & frame["unit_price"].notna(),
            (frame["quantity"] * frame["unit_price"]).round(2),
            np.nan,
        )

    unified = pd.concat([web[unified_cols], mob[unified_cols]], ignore_index=True)
    return unified, product_mapping_df, customer_mapping_df


def run_integration() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Execute Stage 02 integration and export mapped datasets & report."""
    print("=" * 72)
    print("STAGE 02 – DATA MAPPING & INTEGRATION")
    print("=" * 72)

    df_web = pd.read_csv(config.RAW_FILES["website_orders"], dtype=str)
    df_mob = pd.read_csv(config.RAW_FILES["mobile_orders"], dtype=str)
    df_customers = pd.read_csv(config.RAW_FILES["customers"], dtype=str)
    df_products = pd.read_csv(config.RAW_FILES["products"], dtype=str)
    df_catalog = pd.read_csv(config.RAW_FILES["mobile_item_catalog"], dtype=str)

    unified, product_map, customer_map = integrate_orders(df_web, df_mob, df_customers, df_products, df_catalog)

    # Save processed outputs
    unified.to_csv(config.PROCESSED_FILES["unified_orders"], index=False)
    product_map.to_csv(config.PROCESSED_FILES["product_mapping"], index=False)
    customer_map.to_csv(config.PROCESSED_FILES["customer_mapping"], index=False)

    # Build summary tables for Excel mapping report
    summary_source = (
        unified.groupby("source_system", as_index=False)
        .agg(
            total_records=("order_id", "count"),
            unique_orders=("order_id", "nunique"),
            matched_customers=("customer_id", lambda s: int(s.notna().sum())),
            matched_products=("product_id", lambda s: int(s.notna().sum())),
            valid_dates=("order_date", lambda s: int(s.notna().sum())),
        )
    )
    cust_match_summary = (
        unified.groupby(["source_system", "customer_match_status"], as_index=False)
        .size()
        .rename(columns={"size": "record_count"})
    )
    prod_match_summary = (
        unified.groupby(["source_system", "product_match_status"], as_index=False)
        .size()
        .rename(columns={"size": "record_count"})
    )
    unmatched_for_review = unified[
        unified["customer_id"].isna() | unified["product_id"].isna()
    ].head(500)

    write_styled_excel(
        {
            "Integration_Summary": summary_source,
            "Customer_Match_Stats": cust_match_summary,
            "Product_Match_Stats": prod_match_summary,
            "Product_Mapping": product_map,
            "Customer_Mapping_Sample": customer_map.head(500),
            "Review_Queue_Sample": unmatched_for_review,
        },
        config.REPORT_FILES["mapping_xlsx"],
    )

    print("\nIntegration Summary by Source System:")
    print(summary_source.to_string(index=False))
    print("\nCustomer Match Breakdown:")
    print(cust_match_summary.to_string(index=False))
    print(f"\n[SAVED] {config.PROCESSED_FILES['unified_orders']} ({len(unified):,} rows)")
    print(f"[SAVED] {config.PROCESSED_FILES['product_mapping']} ({len(product_map):,} rows)")
    print(f"[SAVED] {config.PROCESSED_FILES['customer_mapping']} ({len(customer_map):,} rows)")
    print(f"[SAVED] {config.REPORT_FILES['mapping_xlsx']}")

    return unified, product_map, customer_map


if __name__ == "__main__":
    run_integration()
