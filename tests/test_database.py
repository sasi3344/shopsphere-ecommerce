"""Automated Acceptance Tests – Database Constraints & Incremental Loading.

Covers:
  - Test Case 03: Duplicate Orders (prevent duplicate order insertion)
  - Test Case 07: Incremental Data Loading (insert only new & update changed records)
  - Foreign key referential integrity enforcement
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

loader = importlib.import_module("src.04_load_mysql")


def _seed_master_tables(engine, backend: str) -> None:
    cust = pd.DataFrame([{
        "customer_id": "CUST0001",
        "customer_name": "Kavya Reddy",
        "email": "kavya@example.com",
        "mobile_number": "9876543210",
        "city": "Hyderabad",
        "registration_date": "2024-05-01",
        "mobile_valid": 1,
        "email_valid": 1,
        "data_quality_flag": "VALID",
        "source_system": "CUSTOMER_MASTER",
    }])
    prod = pd.DataFrame([{
        "product_id": "PROD101",
        "product_name": "Sony Wireless Headphones WH-501",
        "category": "Electronics",
        "brand": "Sony",
        "unit_price": 5000.0,
        "stock_quantity": 20,
        "source_system": "PRODUCT_MASTER",
    }])
    loader.upsert_dataframe(engine, backend, "Customers", cust, "customer_id")
    loader.upsert_dataframe(engine, backend, "Products", prod, "product_id")


def test_case_03_duplicate_order_insertion_prevented(tmp_path: Path):
    """Re-loading the same order must NOT create duplicate rows; raw duplicate INSERT must fail."""
    db_file = tmp_path / "test_dup.db"
    engine, backend = loader.initialize_database(sqlite_path=db_file)
    _seed_master_tables(engine, backend)

    order_df = pd.DataFrame([{
        "order_id": "ORD-WEB-10001",
        "source_system": "WEBSITE",
        "source_order_id": "WEB10001",
        "customer_id": "CUST0001",
        "order_date": "2025-07-01",
        "order_amount": 5000.0,
        "order_status": "PLACED",
        "order_status_raw": "Placed",
    }])

    stats1 = loader.upsert_dataframe(engine, backend, "Orders", order_df, "order_id")
    stats2 = loader.upsert_dataframe(engine, backend, "Orders", order_df, "order_id")

    assert stats1 == {"inserted": 1, "updated": 0, "unchanged": 0}
    assert stats2 == {"inserted": 0, "updated": 0, "unchanged": 1}

    with engine.connect() as conn:
        cnt = conn.execute(text("SELECT COUNT(*) FROM Orders")).scalar_one()
    assert cnt == 1

    # Direct duplicate insert via SQL must violate PK / UNIQUE constraint
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO Orders (order_id, source_system, source_order_id, customer_id, order_date, order_amount, order_status, order_status_raw) "
                "VALUES ('ORD-WEB-99999', 'WEBSITE', 'WEB10001', 'CUST0001', '2025-07-01', 5000.0, 'PLACED', 'Placed')"
            ))

    engine.dispose()


def test_case_07_incremental_loading_inserts_new_and_updates_changed_only(tmp_path: Path):
    """Hourly incremental batch must skip unchanged records, update changed ones, and insert new ones."""
    db_file = tmp_path / "test_inc.db"
    engine, backend = loader.initialize_database(sqlite_path=db_file)
    _seed_master_tables(engine, backend)

    batch_1 = pd.DataFrame([
        {
            "order_id": "ORD-WEB-10001",
            "source_system": "WEBSITE",
            "source_order_id": "WEB10001",
            "customer_id": "CUST0001",
            "order_date": "2025-07-01",
            "order_amount": 5000.0,
            "order_status": "PLACED",
            "order_status_raw": "Placed",
        },
        {
            "order_id": "ORD-MOB-20001",
            "source_system": "MOBILE",
            "source_order_id": "MOB20001",
            "customer_id": "CUST0001",
            "order_date": "2025-07-01",
            "order_amount": 5000.0,
            "order_status": "SHIPPED",
            "order_status_raw": "Shipped",
        },
    ])
    s1 = loader.upsert_dataframe(engine, backend, "Orders", batch_1, "order_id")
    assert s1 == {"inserted": 2, "updated": 0, "unchanged": 0}

    # Batch 2: ORD-WEB-10001 unchanged, ORD-MOB-20001 status changed, ORD-MOB-20002 is brand new
    batch_2 = pd.DataFrame([
        batch_1.iloc[0].to_dict(),
        {
            **batch_1.iloc[1].to_dict(),
            "order_status": "DELIVERED",
            "order_status_raw": "Delivered",
        },
        {
            "order_id": "ORD-MOB-20002",
            "source_system": "MOBILE",
            "source_order_id": "MOB20002",
            "customer_id": "CUST0001",
            "order_date": "2025-07-02",
            "order_amount": 10000.0,
            "order_status": "CONFIRMED",
            "order_status_raw": "Confirmed",
        },
    ])
    s2 = loader.upsert_dataframe(engine, backend, "Orders", batch_2, "order_id")
    assert s2 == {"inserted": 1, "updated": 1, "unchanged": 1}

    with engine.connect() as conn:
        status_updated = conn.execute(
            text("SELECT order_status FROM Orders WHERE order_id = 'ORD-MOB-20001'")
        ).scalar_one()
        total_cnt = conn.execute(text("SELECT COUNT(*) FROM Orders")).scalar_one()

    assert status_updated == "DELIVERED"
    assert total_cnt == 3
    engine.dispose()


def test_foreign_key_constraint_blocks_orphan_order(tmp_path: Path):
    """Database must reject Orders referencing a non-existent customer_id."""
    db_file = tmp_path / "test_fk.db"
    engine, backend = loader.initialize_database(sqlite_path=db_file)
    _seed_master_tables(engine, backend)

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text("PRAGMA foreign_keys = ON;"))
            conn.execute(text(
                "INSERT INTO Orders (order_id, source_system, source_order_id, customer_id, order_date, order_amount, order_status, order_status_raw) "
                "VALUES ('ORD-WEB-BAD', 'WEBSITE', 'WEBBAD', 'CUST9999', '2025-07-01', 1200.0, 'PLACED', 'Placed')"
            ))
    engine.dispose()
