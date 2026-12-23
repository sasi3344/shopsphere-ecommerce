# ShopSphere – E-Commerce Data Integration Project Report

**Project:** Day 03 – Model Hackathon: E-Commerce Data Integration Challenge  
**Client:** ShopSphere – Online Shopping Platform  
**Repository:** [sasi3344/shopsphere-ecommerce](https://github.com/sasi3344/shopsphere-ecommerce)  
**Date:** December 2026

---

## 1. Executive Summary

ShopSphere operated six disconnected datasets across its **Website** and **Mobile Application**, causing duplicated customers, mismatched product IDs (`PROD101` vs. `ITEM501`), inconsistent date/status formats, unverified payments/deliveries, and no unified executive sales view.

This project delivers a complete, reproducible, modular **Data Engineering & BI Platform** that profiles, maps, cleans, loads, analyzes, reconciles, and visualizes all e-commerce data end-to-end:

- **Unified Database:** `ShopSphere_Ecommerce_DB` (MySQL 8 InnoDB production DDL + SQLite dev fallback), **5/5 FK integrity checks PASSED (0 orphans)**.
- **Consolidated Business View:** **3,708** valid unified orders (**1,872** Website | **1,836** Mobile), **₹33,198,050.00** net valid revenue, **₹9,732.64** AOV, **842** repeat customers.
- **Automated Audit & Reconciliation:** **694** exceptions flagged across all 6 required issue classes with zero silent deletion and zero mutation of financial amounts.
- **Executive Dashboards:** Native Excel Management Dashboard, interactive Streamlit + Plotly dashboard, Power BI minimalist theme JSON, and 2K dashboard screenshots.
- **Automated Acceptance Tests:** **10/10 `pytest` tests PASSED** covering all 7 acceptance test cases from the project brief.

---

## 2. Stage 01 – Source Data Discovery & Profiling

Generated reproducibly (`RANDOM_SEED = 42`) via [`src/generate_datasets.py`](../src/generate_datasets.py) and profiled by [`src/01_data_profiling.py`](../src/01_data_profiling.py):

| Dataset | Rows | Columns | Exact Duplicates | PK Duplicates | Completeness |
|---------|-----:|--------:|-----------------:|--------------:|-------------:|
| `website_orders.csv` | 2,045 | 7 | 45 | 45 | 99.57% |
| `mobile_orders.csv` | 2,045 | 7 | 45 | 45 | 99.90% |
| `customers.csv` | 1,030 | 6 | 26 | 30 | 99.35% |
| `products.csv` | 208 | 6 | 8 | 8 | 99.84% |
| `payments.csv` | 3,593 | 6 | 45 | 45 | 100.00% |
| `deliveries.csv` | 3,570 | 6 | 40 | 40 | 94.57% |
| `mobile_item_catalog.csv` | 200 | 5 | 0 | 0 | 100.00% |

**Deliverables:** [`source_data_profiling_report.xlsx`](source_data_profiling_report.xlsx) | [`source_data_profiling_report.csv`](source_data_profiling_report.csv)

---

## 3. Stage 02 – Data Mapping & Integration

Implemented in [`src/02_data_integration.py`](../src/02_data_integration.py):

- **Order ID Standardization:** `WEB10001` → `ORD-WEB-10001`, `MOB20001` → `ORD-MOB-20001` (source ID & `source_system` preserved).
- **Product Mapping:** Auditable cross-walk (`mobile_item_catalog.csv`) maps mobile `item_code` (e.g., `ITEM501`) → canonical `product_id` (`PROD101`).
- **Customer Matching:** Website orders match directly on `customer_id`; mobile orders match exclusively on **normalized 10-digit Indian mobile numbers** (never by name alone). Conflicting shared mobiles are flagged `AMBIGUOUS_MANUAL_REVIEW`.
- **Standardization:** Mixed dates (`DD/MM/YYYY`, `DD-MM-YYYY`, `DD MMM YYYY`, `YYYY/MM/DD`) standardized to ISO `YYYY-MM-DD`; statuses & payment methods mapped to canonical enums.

| Source System | Total Rows | Unique Orders | Matched Customers | Matched Products | Valid Dates |
|---------------|-----------:|--------------:|------------------:|-----------------:|------------:|
| `WEBSITE` | 2,045 | 2,000 | 1,992 | 2,001 | 2,045 |
| `MOBILE` | 2,045 | 2,000 | 1,960 | 1,997 | 2,045 |

**Deliverables:** [`data_mapping_report.xlsx`](data_mapping_report.xlsx) | [`unified_orders.csv`](../data/processed/unified_orders.csv) | [`product_mapping.csv`](../data/processed/product_mapping.csv) | [`customer_mapping.csv`](../data/processed/customer_mapping.csv)

---

## 4. Stage 03 – Data Cleaning & Transformation

Implemented in [`src/03_data_cleaning.py`](../src/03_data_cleaning.py). Every rejected record is quarantined in [`data/processed/rejected/`](../data/processed/rejected/) with an explicit `rejection_reason` — **never silently deleted**.

| Entity | Input Rows | Cleaned Rows | Rejected / Quarantined | Acceptance Rate |
|--------|-----------:|-------------:|-----------------------:|----------------:|
| Customers | 1,030 | 1,000 | 30 | 97.09% |
| Products | 208 | 200 | 8 | 96.15% |
| Orders (Unified) | 4,090 | 3,708 | 382 | 90.66% |
| Payments | 3,593 | 3,548 | 45 | 98.75% |
| Deliveries | 3,570 | 3,530 | 40 | 98.88% |

**Deliverable:** [`data_quality_report.xlsx`](data_quality_report.xlsx)

---

## 5. Stage 04 – Central Database (`ShopSphere_Ecommerce_DB`)

- **Production MySQL 8 DDL:** [`sql/01_create_database.sql`](../sql/01_create_database.sql), [`sql/02_create_tables.sql`](../sql/02_create_tables.sql), [`sql/03_create_indexes.sql`](../sql/03_create_indexes.sql)
- **Loader:** [`src/04_load_mysql.py`](../src/04_load_mysql.py) using SQLAlchemy with `.env`-configured credentials, idempotent upsert logic, and automatic SQLite dev fallback.
- **Tables Loaded:** `Customers` (1,000), `Products` (200), `Orders` (3,708), `Order_Items` (3,708), `Payments` (3,458 FK-valid), `Deliveries` (3,477 FK-valid).
- **Quarantined FK Orphans Preserved for Audit:** `90` orphan payments and `53` orphan deliveries retained in processed CSVs for Stage 06.
- **Foreign Key Integrity Checks:** **5/5 PASS (0 orphans)**.
- **Incremental Re-Run Check:** `inserted=0, updated=0, unchanged=ALL` across every table.

---

## 6. Stage 05 – Business Data Analysis (18 SQL Queries)

SQL queries stored in [`sql/04_business_analysis.sql`](../sql/04_business_analysis.sql) and executed by [`src/business_analysis.py`](../src/business_analysis.py). Revenue calculations strictly deduplicate at **Order** grain to prevent double-counting.

| KPI Metric | Value |
|------------|------:|
| Website Orders | 1,872 |
| Mobile App Orders | 1,836 |
| Total Unified Orders | 3,708 |
| Gross Order Value (INR) | ₹36,406,747.00 |
| Net Valid Revenue *(excl. Cancelled/Returned)* | ₹33,198,050.00 |
| Average Order Value (INR) | ₹9,732.64 |
| Failed Payment Records *(DB-matched)* | 292 |
| Cancelled Orders | 189 |
| Orders Pending Delivery | 1,103 |
| Low-Stock High-Sales SKUs (≤20 stock) | 18 |
| Repeat Customers (≥2 valid orders) | 842 |
| Orders with Payment Amount Mismatch | 127 |

**Deliverables:** [`business_analysis_report.xlsx`](business_analysis_report.xlsx) | [`charts/`](charts/)

---

## 7. Stage 06 – Order Reconciliation Engine

Implemented in [`src/05_reconciliation_engine.py`](../src/05_reconciliation_engine.py). Financial records are **never automatically modified** — all discrepancies are flagged for review with expected value, actual value, severity, description, and recommended action.

| Issue Type | Severity | Count |
|------------|----------|------:|
| `ORDER_WITHOUT_PAYMENT` | HIGH | 204 |
| `PAID_ORDER_MISSING_DELIVERY` | HIGH | 128 |
| `PAYMENT_AMOUNT_MISMATCH` | HIGH | 99 |
| `CANCELLED_ORDER_PAID` | CRITICAL | 75 |
| `ORPHAN_PAYMENT_NO_ORDER` | CRITICAL | 66 |
| `ORDER_WITHOUT_PAYMENT` | MEDIUM | 46 |
| `PAYMENT_AMOUNT_MISMATCH` | CRITICAL | 28 |
| `CANCELLED_ORDER_DELIVERED` | CRITICAL | 24 |
| `ORPHAN_PAYMENT_NO_ORDER` | MEDIUM | 24 |
| **TOTAL** | **ALL** | **694** |

**Deliverables:** [`order_reconciliation_report.xlsx`](order_reconciliation_report.xlsx) | [`order_reconciliation_report.csv`](order_reconciliation_report.csv)

---

## 8. Stage 07 – Management Dashboard

All dashboard deliverables match the minimalist royal-blue-on-white Power BI executive design:

- **Excel Management Dashboard (live formulas + native charts + filterable tabs):** [`ShopSphere_Management_Dashboard.xlsx`](ShopSphere_Management_Dashboard.xlsx)
- **Interactive Streamlit + Plotly Dashboard:** [`dashboard/app.py`](../dashboard/app.py) (`streamlit run dashboard/app.py`)
- **Power BI Minimalist Theme JSON:** [`shopsphere_powerbi_theme.json`](shopsphere_powerbi_theme.json)
- **Dashboard Screenshots:** [View Gallery (`docs/OUTPUT_SCREENSHOTS.md`)](../docs/OUTPUT_SCREENSHOTS.md)

---

## 9. Related Documentation

- **Architecture & ER Diagram:** [`docs/ARCHITECTURE_DIAGRAM.md`](../docs/ARCHITECTURE_DIAGRAM.md)
- **Output Screenshots Gallery:** [`docs/OUTPUT_SCREENSHOTS.md`](../docs/OUTPUT_SCREENSHOTS.md)
- **Automated Testing Report:** [`reports/TESTING_REPORT.md`](TESTING_REPORT.md)
- **Project Setup & Execution Guide:** [`README.md`](../README.md)
