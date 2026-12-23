"""Automated Acceptance Tests – Order Reconciliation Engine.

Covers:
  - Test Case 04: Payment Mismatch (₹5,000 order vs ₹4,500 payment)
  - Test Case 05: Missing Delivery Record (paid order without delivery)
  - Test Case 06: Cancelled Order with Successful Payment
  - Additional checks: orphan payments & cancelled-but-delivered conflicts
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

recon = importlib.import_module("src.05_reconciliation_engine")


def test_case_04_payment_amount_mismatch_5000_vs_4500():
    """Order worth ₹5,000 with successful payment of ₹4,500 must be flagged without altering data."""
    orders = pd.DataFrame([
        {"order_id": "ORD-WEB-10101", "order_amount": 5000.00, "order_status": "DELIVERED"},
    ])
    payments = pd.DataFrame([
        {"payment_id": "PAY001", "order_id": "ORD-WEB-10101", "payment_amount": 4500.00, "payment_status": "SUCCESS"},
    ])
    deliveries = pd.DataFrame([
        {"delivery_id": "DEL001", "order_id": "ORD-WEB-10101", "courier_partner": "BlueDart", "delivery_status": "DELIVERED"},
    ])

    issues, _ = recon.reconcile_datasets(orders, payments, deliveries)
    mismatch = issues[issues["Issue Type"] == "PAYMENT_AMOUNT_MISMATCH"]

    assert len(mismatch) == 1
    assert mismatch.iloc[0]["Order ID"] == "ORD-WEB-10101"
    assert "5,000.00" in mismatch.iloc[0]["Expected Value"]
    assert "4,500.00" in mismatch.iloc[0]["Actual Value"]
    # Ensure financial record was NOT mutated
    assert float(payments.loc[0, "payment_amount"]) == 4500.00


def test_case_05_missing_delivery_record_for_paid_order():
    """Order with SUCCESS payment and no delivery record must be flagged HIGH severity."""
    orders = pd.DataFrame([
        {"order_id": "ORD-MOB-20500", "order_amount": 2499.00, "order_status": "CONFIRMED"},
    ])
    payments = pd.DataFrame([
        {"payment_id": "PAY002", "order_id": "ORD-MOB-20500", "payment_amount": 2499.00, "payment_status": "SUCCESS"},
    ])
    deliveries = pd.DataFrame(columns=["delivery_id", "order_id", "courier_partner", "delivery_status"])

    issues, _ = recon.reconcile_datasets(orders, payments, deliveries)
    missing_del = issues[issues["Issue Type"] == "PAID_ORDER_MISSING_DELIVERY"]

    assert len(missing_del) == 1
    assert missing_del.iloc[0]["Order ID"] == "ORD-MOB-20500"
    assert missing_del.iloc[0]["Severity"] == "HIGH"


def test_case_06_cancelled_order_with_successful_payment():
    """CANCELLED order with SUCCESS payment must be flagged CRITICAL."""
    orders = pd.DataFrame([
        {"order_id": "ORD-WEB-10999", "order_amount": 3200.00, "order_status": "CANCELLED"},
    ])
    payments = pd.DataFrame([
        {"payment_id": "PAY003", "order_id": "ORD-WEB-10999", "payment_amount": 3200.00, "payment_status": "SUCCESS"},
    ])
    deliveries = pd.DataFrame([
        {"delivery_id": "DEL003", "order_id": "ORD-WEB-10999", "courier_partner": "Delhivery", "delivery_status": "DELIVERED"},
    ])

    issues, _ = recon.reconcile_datasets(orders, payments, deliveries)

    assert ((issues["Issue Type"] == "CANCELLED_ORDER_PAID") & (issues["Severity"] == "CRITICAL")).any()
    assert ((issues["Issue Type"] == "CANCELLED_ORDER_DELIVERED") & (issues["Severity"] == "CRITICAL")).any()


def test_orphan_payment_and_missing_payment_detected():
    orders = pd.DataFrame([
        {"order_id": "ORD-WEB-11000", "order_amount": 1500.00, "order_status": "DELIVERED"},
    ])
    payments = pd.DataFrame([
        {"payment_id": "PAY999", "order_id": "ORD-WEB-99999", "payment_amount": 1500.00, "payment_status": "SUCCESS"},
    ])
    deliveries = pd.DataFrame([
        {"delivery_id": "DEL999", "order_id": "ORD-WEB-11000", "courier_partner": "DTDC", "delivery_status": "DELIVERED"},
    ])

    issues, _ = recon.reconcile_datasets(orders, payments, deliveries)

    assert (issues["Issue Type"] == "ORDER_WITHOUT_PAYMENT").any()
    assert (issues["Issue Type"] == "ORPHAN_PAYMENT_NO_ORDER").any()
