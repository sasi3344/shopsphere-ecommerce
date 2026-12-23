# ShopSphere – Automated Testing & Validation Report

**Test Framework:** `pytest 8.3.5` (Python 3.10.0, Windows)  
**Test Execution Date:** 2026-12-23  
**Overall Result:** **10 / 10 PASSED (100%)**  
**Foreign Key Integrity:** **5 / 5 PASSED (0 Orphans)**  
**Pipeline Idempotency:** **PASSED (`0 inserted, 0 updated, all unchanged` on re-run)**

---

## 1. Hackathon Acceptance Test Matrix (All 7 Brief Test Cases)

| Brief Test Case | Description | Test Function | File | Result |
|-----------------|-------------|---------------|------|--------|
| **TC-01** | Customer Matching – prevent merging two different customers sharing the same name (`Rohan Sharma`) & flag shared-mobile conflicts for manual review | `test_case_01_customer_matching_no_false_name_merge` | [`test_data_integration.py`](../tests/test_data_integration.py) | **PASS** |
| **TC-02** | Product Mapping – map Website `PROD101` and Mobile `ITEM501` to canonical `PROD101` | `test_case_02_product_mapping_prod101_and_item501` | [`test_data_integration.py`](../tests/test_data_integration.py) | **PASS** |
| **TC-03** | Duplicate Orders – prevent duplicate insertion during integration & enforce PK/UNIQUE constraint | `test_case_03_duplicate_order_insertion_prevented` | [`test_database.py`](../tests/test_database.py) | **PASS** |
| **TC-04** | Payment Mismatch – detect ₹5,000 order vs. ₹4,500 payment without modifying financial amount | `test_case_04_payment_amount_mismatch_5000_vs_4500` | [`test_reconciliation.py`](../tests/test_reconciliation.py) | **PASS** |
| **TC-05** | Missing Delivery – identify successful payments without delivery record (`HIGH`) | `test_case_05_missing_delivery_record_for_paid_order` | [`test_reconciliation.py`](../tests/test_reconciliation.py) | **PASS** |
| **TC-06** | Cancelled Order – identify cancelled orders with successful payments (`CRITICAL`) & delivered-after-cancel conflicts | `test_case_06_cancelled_order_with_successful_payment` | [`test_reconciliation.py`](../tests/test_reconciliation.py) | **PASS** |
| **TC-07** | Incremental Loading – process only new (`inserted=1`) and changed (`updated=1`) records; skip unchanged (`unchanged=1`) | `test_case_07_incremental_loading_inserts_new_and_updates_changed_only` | [`test_database.py`](../tests/test_database.py) | **PASS** |

### Additional Automated Unit & Integrity Tests

| Test Function | File | Coverage | Result |
|---------------|------|----------|--------|
| `test_mobile_and_date_standardization_helpers` | [`test_data_integration.py`](../tests/test_data_integration.py) | `+91`, `0`, hyphenated & invalid Indian mobiles; mixed date formats; canonical order IDs | **PASS** |
| `test_foreign_key_constraint_blocks_orphan_order` | [`test_database.py`](../tests/test_database.py) | Verifies DB `IntegrityError` when inserting order with missing `customer_id` | **PASS** |
| `test_orphan_payment_and_missing_payment_detected` | [`test_reconciliation.py`](../tests/test_reconciliation.py) | Verifies `ORDER_WITHOUT_PAYMENT` & `ORPHAN_PAYMENT_NO_ORDER` flags | **PASS** |

---

## 2. Live `pytest -v` Output

```text
============================= test session starts =============================
platform win32 -- Python 3.10.0, pytest-8.3.5, pluggy-1.7.0 -- C:\Users\sasid\AppData\Local\Programs\Python\Python310\python.exe
cachedir: .pytest_cache
plugins: anyio-4.8.0
collecting ... collected 10 items

tests/test_data_integration.py::test_case_01_customer_matching_no_false_name_merge PASSED [ 10%]
tests/test_data_integration.py::test_case_02_product_mapping_prod101_and_item501 PASSED [ 20%]
tests/test_data_integration.py::test_mobile_and_date_standardization_helpers PASSED [ 30%]
tests/test_database.py::test_case_03_duplicate_order_insertion_prevented PASSED [ 40%]
tests/test_database.py::test_case_07_incremental_loading_inserts_new_and_updates_changed_only PASSED [ 50%]
tests/test_database.py::test_foreign_key_constraint_blocks_orphan_order PASSED [ 60%]
tests/test_reconciliation.py::test_case_04_payment_amount_mismatch_5000_vs_4500 PASSED [ 70%]
tests/test_reconciliation.py::test_case_05_missing_delivery_record_for_paid_order PASSED [ 80%]
tests/test_reconciliation.py::test_case_06_cancelled_order_with_successful_payment PASSED [ 90%]
tests/test_reconciliation.py::test_orphan_payment_and_missing_payment_detected PASSED [100%]

============================= 10 passed in 7.41s ==============================
```

---

## 3. End-to-End Database & Pipeline Validation

### Foreign Key Integrity Validation (`src/04_load_mysql.py`)
```text
[PASS] Orders -> Customers orphans: 0
[PASS] Order_Items -> Orders orphans: 0
[PASS] Order_Items -> Products orphans: 0
[PASS] Payments -> Orders orphans: 0
[PASS] Deliveries -> Orders orphans: 0
```

### Idempotent Re-Run Check (`src/04_load_mysql.py`)
```text
- Customers   : inserted=0, updated=0, unchanged=1,000
- Products    : inserted=0, updated=0, unchanged=200
- Orders      : inserted=0, updated=0, unchanged=3,708
- Order_Items : inserted=0, updated=0, unchanged=3,708
- Payments    : inserted=0, updated=0, unchanged=3,458
- Deliveries  : inserted=0, updated=0, unchanged=3,477
```

### Dashboard & Artifact Checks
- `reports/shopsphere_powerbi_theme.json` → `THEME_JSON=OK`
- `dashboard/app.py` → Syntax OK, headless Streamlit health check `200 ok`
- `reports/ShopSphere_Management_Dashboard.xlsx` → Generated with live Excel formulas & native charts
- `reports/dashboard_page1_overview.png` & `reports/dashboard_page2_operations.png` → Visually verified (zero overlaps/clipping)

---

## 4. Environment Note
`pytest` is pinned to `>=7.4.0,<9.0.0` (`8.3.5` installed) in [`requirements.txt`](../requirements.txt) to avoid a known `pytest 9.2.0` `NodeId._str_cache` incompatibility on Python 3.10.0.
