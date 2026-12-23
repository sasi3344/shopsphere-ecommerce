"""Automated Acceptance Tests – Data Mapping & Integration.

Covers:
  - Test Case 01: Customer Matching (never merge different people sharing the same name!)
  - Test Case 02: Product Mapping (map PROD101 & ITEM501 to one central product)
  - Normalization utilities (mobile numbers, mixed date formats, order IDs)
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.utils import normalize_mobile, parse_flexible_date, standardize_order_id

integration = importlib.import_module("src.02_data_integration")


def test_case_01_customer_matching_no_false_name_merge():
    """Two different people named 'Rohan Sharma' must NOT be merged together."""
    customers = pd.DataFrame([
        {
            "customer_id": "CUST001",
            "customer_name": "Rohan Sharma",
            "email": "rohan.one@gmail.com",
            "mobile_number": "+91 98765 43210",
            "city": "Bengaluru",
            "registration_date": "2024-01-10",
        },
        {
            "customer_id": "CUST002",
            "customer_name": "Rohan Sharma",
            "email": "rohan.two@gmail.com",
            "mobile_number": "9123456789",
            "city": "Mumbai",
            "registration_date": "2024-02-15",
        },
        # Ambiguous conflict: two distinct customer_ids sharing exact same mobile
        {
            "customer_id": "CUST003",
            "customer_name": "Ananya Iyer",
            "email": "ananya.a@gmail.com",
            "mobile_number": "9000011111",
            "city": "Chennai",
            "registration_date": "2024-03-01",
        },
        {
            "customer_id": "CUST004",
            "customer_name": "Ananya Iyer",
            "email": "ananya.b@gmail.com",
            "mobile_number": "+91-9000011111",
            "city": "Chennai",
            "registration_date": "2024-03-05",
        },
    ])
    mobile_orders = pd.DataFrame([
        {"mobile_order_id": "MOB1", "customer_mobile": "09876543210", "item_code": "ITEM501", "purchase_date": "2025-05-01", "item_quantity": 1, "selling_price": 5000, "status": "DELIVERED"},
        {"mobile_order_id": "MOB2", "customer_mobile": "+91-9123456789", "item_code": "ITEM501", "purchase_date": "2025-05-02", "item_quantity": 1, "selling_price": 5000, "status": "DELIVERED"},
        {"mobile_order_id": "MOB3", "customer_mobile": "9000011111", "item_code": "ITEM501", "purchase_date": "2025-05-03", "item_quantity": 1, "selling_price": 5000, "status": "DELIVERED"},
    ])
    products = pd.DataFrame([{"product_id": "PROD101", "product_name": "Sony Headphones", "category": "Electronics", "brand": "Sony", "unit_price": 5000, "stock_quantity": 10}])
    catalog = pd.DataFrame([{"item_code": "ITEM501", "product_id": "PROD101", "source_system": "MOBILE", "sku_description": "Sony Headphones", "mapping_status": "VERIFIED"}])
    web_orders = pd.DataFrame(columns=["website_order_id", "customer_id", "product_id", "order_date", "quantity", "unit_price", "order_status"])

    unified, _, cust_map = integration.integrate_orders(web_orders, mobile_orders, customers, products, catalog)

    m1 = unified.loc[unified["order_id"] == "ORD-MOB-1", "customer_id"].iloc[0]
    m2 = unified.loc[unified["order_id"] == "ORD-MOB-2", "customer_id"].iloc[0]
    m3_cid = unified.loc[unified["order_id"] == "ORD-MOB-3", "customer_id"].iloc[0]
    m3_status = unified.loc[unified["order_id"] == "ORD-MOB-3", "customer_match_status"].iloc[0]

    assert m1 == "CUST001"
    assert m2 == "CUST002"
    assert m1 != m2
    assert pd.isna(m3_cid)
    assert "AMBIGUOUS" in m3_status
    assert (cust_map["match_status"] == "AMBIGUOUS_MANUAL_REVIEW").any()


def test_case_02_product_mapping_prod101_and_item501():
    """Website PROD101 and Mobile ITEM501 must resolve to the same canonical product_id PROD101."""
    customers = pd.DataFrame([
        {"customer_id": "CUST100", "customer_name": "Arjun Mehta", "email": "arjun@example.com", "mobile_number": "9876501234", "city": "Pune", "registration_date": "2024-01-01"},
    ])
    products = pd.DataFrame([
        {"product_id": "PROD101", "product_name": "Sony Wireless Headphones WH-501", "category": "Electronics", "brand": "Sony", "unit_price": 5000.0, "stock_quantity": 25},
    ])
    catalog = pd.DataFrame([
        {"item_code": "ITEM501", "product_id": "PROD101", "source_system": "MOBILE", "sku_description": "Sony WH-501", "mapping_status": "VERIFIED"},
    ])
    web_orders = pd.DataFrame([
        {"website_order_id": "WEB5001", "customer_id": "CUST100", "product_id": "PROD101", "order_date": "15/06/2025", "quantity": 1, "unit_price": 5000.0, "order_status": "Delivered"},
    ])
    mob_orders = pd.DataFrame([
        {"mobile_order_id": "MOB6001", "customer_mobile": "+91 98765 01234", "item_code": "ITEM501", "purchase_date": "16-06-2025", "item_quantity": 1, "selling_price": 5000.0, "status": "completed"},
    ])

    unified, product_map, _ = integration.integrate_orders(web_orders, mob_orders, customers, products, catalog)

    assert len(unified) == 2
    assert set(unified["product_id"].tolist()) == {"PROD101"}
    assert set(unified["source_product_code"].tolist()) == {"PROD101", "ITEM501"}
    assert set(unified["order_status"].tolist()) == {"DELIVERED"}
    assert set(unified["order_date"].tolist()) == {"2025-06-15", "2025-06-16"}
    assert (product_map["canonical_product_id"] == "PROD101").all()


def test_mobile_and_date_standardization_helpers():
    assert normalize_mobile("+91 98765 43210") == "9876543210"
    assert normalize_mobile("09876543210") == "9876543210"
    assert normalize_mobile("91-9876543210") == "9876543210"
    assert normalize_mobile("1234567890") is None
    assert normalize_mobile("98ABC12345") is None

    assert parse_flexible_date("2025-08-21") == "2025-08-21"
    assert parse_flexible_date("21/08/2025") == "2025-08-21"
    assert parse_flexible_date("21-08-2025") == "2025-08-21"
    assert parse_flexible_date("21 Aug 2025") == "2025-08-21"

    assert standardize_order_id("WEB10001", "WEBSITE") == "ORD-WEB-10001"
    assert standardize_order_id("MOB20001", "MOBILE") == "ORD-MOB-20001"
