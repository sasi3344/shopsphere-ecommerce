# ShopSphere – E-Commerce Data Integration Platform

A complete, modular, end-to-end **Data Engineering & Business Intelligence** solution built for **Day 03 – E-Commerce Data Integration Challenge**. It consolidates siloed Website, Mobile App, Customer, Product, Payment, and Delivery datasets into a single normalized relational database (`ShopSphere_Ecommerce_DB`), audits data quality & reconciliation discrepancies, executes 18 analytical SQL queries, and powers an interactive executive **Streamlit + Plotly** dashboard.

---

## 1. Business Problem

ShopSphere sells products across its **Website** and **Mobile Application**, maintaining six disconnected datasets. Management faces critical operational blind spots:

- Duplicate customer and product records across platforms (`PROD101` on Website vs. `ITEM501` on Mobile).
- Inconsistent date formats, mobile number styles, casing, and order status labels.
- Unsynchronized order, payment, and delivery records (missing payments, orphan payments, amount mismatches, cancelled orders that were still paid or delivered).
- No unified database or consolidated executive reporting layer.

## 2. Project Objectives

1. **Discover & Profile** all source systems, completeness, duplicates, and cross-channel schemas.
2. **Integrate & Map** Website and Mobile orders into one canonical schema with full source lineage — never merging customers on name alone.
3. **Clean & Quarantine** duplicates and invalid rows separately without silently deleting records or mutating financial transactions.
4. **Architect & Load** a normalized MySQL 8 database (`ShopSphere_Ecommerce_DB`) with PK/FK integrity, indexes, and idempotent incremental upsert support (plus an automatic SQLite development fallback when MySQL is unavailable).
5. **Analyze** business KPIs across 18 non-double-counted SQL queries and export executive Excel workbooks & charts.
6. **Reconcile** all six financial/fulfillment exception classes into an actionable audit report.
7. **Visualize** trends, channels, customers, payments, deliveries, and anomalies in an interactive Streamlit management dashboard.
8. **Verify** all seven acceptance test cases using automated `pytest` tests.

---

## 3. Architecture & Workflow

```mermaid
flowchart LR
    subgraph Sources["Raw Source Systems (data/raw)"]
        W["website_orders.csv"]
        M["mobile_orders.csv"]
        C["customers.csv"]
        P["products.csv + mobile_item_catalog.csv"]
        PAY["payments.csv"]
        DEL["deliveries.csv"]
    end

    S1["Stage 01: Profiling\n01_data_profiling.py"]
    S2["Stage 02: Mapping & Integration\n02_data_integration.py"]
    S3["Stage 03: Cleaning & Quarantine\n03_data_cleaning.py"]
    S4["Stage 04: Central DB Load\nShopSphere_Ecommerce_DB\n(MySQL 8 / SQLite Fallback)"]
    S5["Stage 05: SQL Analytics\n18 Queries + Excel + Charts"]
    S6["Stage 06: Reconciliation Engine\n05_reconciliation_engine.py"]
    S7["Stage 07: Management Dashboard\nStreamlit + Plotly"]

    Sources --> S1
    Sources --> S2
    S2 --> S3
    S3 -->|"Cleaned CSVs"| S4
    S3 -.->|"Quarantined Rejects"| R["data/processed/rejected/"]
    S4 --> S5
    S3 -->|"Incl. Orphans"| S6
    S4 --> S7
    S6 --> S7
```

---

## 4. Technology Stack

| Layer | Technologies |
|-------|--------------|
| Programming | Python 3.10+ |
| Data Engineering | Pandas, NumPy, openpyxl |
| Database & ORM | MySQL 8 (InnoDB), SQLAlchemy 2.0, PyMySQL, python-dotenv, SQLite (dev fallback) |
| Visualization & BI | Streamlit, Plotly, Matplotlib, Seaborn |
| Quality & Testing | pytest |

---

## 5. Dataset Descriptions (`data/raw/`)

Generated reproducibly with a fixed seed (`RANDOM_SEED = 42`) via `src/generate_datasets.py`:

| File | Records | Required Columns | Intentional Data-Quality Issues |
|------|--------:|------------------|---------------------------------|
| `website_orders.csv` | 2,045 | `website_order_id`, `customer_id`, `product_id`, `order_date`, `quantity`, `unit_price`, `order_status` | Duplicates, missing customer IDs, invalid product SKUs, invalid prices/quantities, mixed date formats & statuses |
| `mobile_orders.csv` | 2,045 | `mobile_order_id`, `customer_mobile`, `item_code`, `purchase_date`, `item_quantity`, `selling_price`, `status` | Duplicates, formatted/invalid/unmatched mobiles, invalid `item_code`, mixed dates & statuses |
| `customers.csv` | 1,030 | `customer_id`, `customer_name`, `email`, `mobile_number`, `city`, `registration_date` | Duplicate IDs, shared customer names (different people), invalid mobiles, missing emails/cities |
| `products.csv` | 208 | `product_id`, `product_name`, `category`, `brand`, `unit_price`, `stock_quantity` | Duplicate SKUs, missing brands, low-stock high-velocity SKUs (`PROD101` included) |
| `mobile_item_catalog.csv` | 200 | `item_code`, `product_id`, `source_system`, `sku_description`, `mapping_status` | Cross-walk mapping `ITEM501` → `PROD101` and all mobile SKUs |
| `payments.csv` | 3,593 | `payment_id`, `order_reference`, `payment_date`, `payment_method`, `payment_amount`, `payment_status` | Duplicates, orphan payments, failed payments, ₹5,000 vs ₹4,500 mismatch, cancelled-paid orders |
| `deliveries.csv` | 3,570 | `delivery_id`, `order_reference`, `courier_partner`, `dispatch_date`, `delivery_date`, `delivery_status` | Duplicates, orphan deliveries, missing deliveries for paid orders, cancelled orders marked delivered |

---

## 6. Database Schema (`ShopSphere_Ecommerce_DB`)

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_in
    ORDERS ||--o{ PAYMENTS : paid_by
    ORDERS ||--o{ DELIVERIES : fulfilled_by

    CUSTOMERS {
        varchar customer_id PK
        varchar customer_name
        varchar email
        varchar mobile_number
        varchar city
        date registration_date
        tinyint mobile_valid
        tinyint email_valid
        varchar data_quality_flag
    }
    PRODUCTS {
        varchar product_id PK
        varchar product_name
        varchar category
        varchar brand
        decimal unit_price
        int stock_quantity
    }
    ORDERS {
        varchar order_id PK
        enum source_system
        varchar source_order_id
        varchar customer_id FK
        date order_date
        decimal order_amount
        varchar order_status
    }
    ORDER_ITEMS {
        varchar order_item_id PK
        varchar order_id FK
        varchar product_id FK
        varchar source_product_code
        int quantity
        decimal unit_price
        decimal line_total
    }
    PAYMENTS {
        varchar payment_id PK
        varchar order_id FK
        varchar order_reference_raw
        date payment_date
        varchar payment_method
        decimal payment_amount
        varchar payment_status
        varchar payment_validation_flag
    }
    DELIVERIES {
        varchar delivery_id PK
        varchar order_id FK
        varchar order_reference_raw
        varchar courier_partner
        date dispatch_date
        date delivery_date
        varchar delivery_status
    }
```

SQL scripts are stored in `sql/`:
- [`sql/01_create_database.sql`](sql/01_create_database.sql) – creates `ShopSphere_Ecommerce_DB`
- [`sql/02_create_tables.sql`](sql/02_create_tables.sql) – creates all 6 InnoDB tables with PK, FK, UNIQUE, and CHECK constraints
- [`sql/03_create_indexes.sql`](sql/03_create_indexes.sql) – creates analytics & reconciliation indexes
- [`sql/04_business_analysis.sql`](sql/04_business_analysis.sql) – all 18 production MySQL 8 analytical queries

---

## 7. Folder Structure

```text
shopsphere-ecommerce/
├── config/
│   └── config.py                  # Paths, env-based DB config, status vocabularies
├── data/
│   ├── raw/                       # Generated source CSVs + mobile_item_catalog.csv
│   └── processed/                 # Unified & cleaned CSVs + SQLite dev DB
│       └── rejected/              # Quarantined duplicates & invalid records
├── src/
│   ├── utils.py                   # Normalization, date parsing, DB engine, Excel styling
│   ├── generate_datasets.py       # Reproducible Indian e-commerce dataset generator
│   ├── 01_data_profiling.py       # Stage 01 – Source Data Discovery
│   ├── 02_data_integration.py     # Stage 02 – Data Mapping & Integration
│   ├── 03_data_cleaning.py        # Stage 03 – Data Cleaning & Transformation
│   ├── 04_load_mysql.py           # Stage 04 – Schema Deployment & Incremental Upsert
│   ├── business_analysis.py       # Stage 05 – 18 SQL Queries, Excel & PNG Charts
│   └── 05_reconciliation_engine.py# Stage 06 – Order Reconciliation Engine
├── sql/
│   ├── 01_create_database.sql
│   ├── 02_create_tables.sql
│   ├── 03_create_indexes.sql
│   └── 04_business_analysis.sql
├── dashboard/
│   └── app.py                     # Stage 07 – Interactive Streamlit + Plotly Dashboard
├── reports/                       # Generated Excel, CSV & PNG chart deliverables
│   └── charts/
├── tests/
│   ├── test_data_integration.py   # Acceptance Tests 01 & 02 + normalization
│   ├── test_reconciliation.py     # Acceptance Tests 04, 05 & 06 + orphans
│   └── test_database.py           # Acceptance Tests 03 & 07 + FK integrity
├── .env.example
├── .gitignore
├── main.py                        # End-to-end master ETL runner
├── requirements.txt
└── README.md
```

---

## 8. Setup & Execution

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Configure MySQL 8 (Recommended for Production)
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Update your local MySQL 8 credentials in `.env`:
   ```env
   DB_BACKEND=mysql
   MYSQL_HOST=localhost
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=your_password
   MYSQL_DATABASE=ShopSphere_Ecommerce_DB
   ```
3. *(Optional)* Manual SQL execution in MySQL Workbench / CLI:
   ```bash
   mysql -u root -p < sql/01_create_database.sql
   mysql -u root -p < sql/02_create_tables.sql
   mysql -u root -p < sql/03_create_indexes.sql
   ```
   > **Note (Development Fallback):** If MySQL 8 is not installed or credentials are not set, `DB_BACKEND=auto` automatically falls back to a local SQLite database (`data/processed/shopsphere_ecommerce.db`) with `PRAGMA foreign_keys = ON`. The MySQL 8 production SQL scripts remain untouched.

### Run the Complete Pipeline
```bash
python main.py
```
Reuse existing raw datasets or force a backend:
```bash
python main.py --skip-generate --backend sqlite
```

### Run Individual Stages
```bash
python src/generate_datasets.py
python src/01_data_profiling.py
python src/02_data_integration.py
python src/03_data_cleaning.py
python src/04_load_mysql.py
python src/business_analysis.py
python src/05_reconciliation_engine.py
```

### Launch the Interactive Dashboard
```bash
streamlit run dashboard/app.py
```

### Run Automated Acceptance Tests
```bash
pytest -v
```

---

## 9. Expected Deliverables (`reports/`)

| Deliverable | File |
|-------------|------|
| Source Data Profiling Report | `reports/source_data_profiling_report.xlsx` & `.csv` |
| Data Mapping & Integration Report | `reports/data_mapping_report.xlsx` |
| Data Quality Report | `reports/data_quality_report.xlsx` |
| Business Analysis Report (18 Queries) | `reports/business_analysis_report.xlsx` |
| Order Reconciliation Report | `reports/order_reconciliation_report.xlsx` & `.csv` |
| Executive Static Charts | `reports/charts/*.png` |

---

## 10. Acceptance Test Coverage (All 7 Brief Test Cases)

| # | Test Case | Test File | Verification |
|---|-----------|-----------|--------------|
| 01 | Customer Matching | `tests/test_data_integration.py` | Prevents merging two customers sharing the same name; flags shared-mobile conflicts for manual review |
| 02 | Product Mapping | `tests/test_data_integration.py` | Maps Website `PROD101` and Mobile `ITEM501` to canonical `PROD101` |
| 03 | Duplicate Orders | `tests/test_database.py` | Idempotent upsert skips duplicates; PK + UNIQUE constraint blocks raw duplicate inserts |
| 04 | Payment Mismatch | `tests/test_reconciliation.py` | Flags ₹5,000 order vs. ₹4,500 payment as `PAYMENT_AMOUNT_MISMATCH` without mutating payment amount |
| 05 | Missing Delivery | `tests/test_reconciliation.py` | Flags paid orders lacking delivery records as `PAID_ORDER_MISSING_DELIVERY` (`HIGH`) |
| 06 | Cancelled Order Paid | `tests/test_reconciliation.py` | Flags cancelled orders with successful payments (`CRITICAL`) and delivered-after-cancel conflicts |
| 07 | Incremental Loading | `tests/test_database.py` | Processes hourly deltas: inserts new records, updates changed rows, skips unchanged rows |

---

## 11. Challenges & Solutions

| Challenge | Solution Implemented |
|-----------|----------------------|
| False customer merges on common Indian names (e.g., *Rohan Sharma*) | Joined exclusively on verified `customer_id` or normalized 10-digit mobile numbers; conflicting shared mobiles are quarantined as `AMBIGUOUS_MANUAL_REVIEW`. |
| Different SKU IDs across channels (`PROD101` vs. `ITEM501`) | Added an auditable `mobile_item_catalog.csv` cross-walk mapped into `product_mapping.csv` while preserving `source_product_code`. |
| Revenue double-counting when joining Payments/Deliveries | Modeled `Orders` (header) separate from `Order_Items`, `Payments`, and `Deliveries`, and aggregated payments/deliveries to order grain before joining. |
| Preserving bad data for compliance audits | Quarantined rejected rows into `data/processed/rejected/*.csv` with explicit `rejection_reason` tags and never modified financial transaction amounts. |
| Local development without MySQL 8 installed | Kept pure MySQL 8 production SQL scripts in `sql/` and provided a seamless SQLAlchemy SQLite dev fallback with foreign keys enforced. |

---

## 12. Individual Contribution Template (Hackathon Submission)

| Role | Name | Task Assigned | Key Implementation | Commit / Notes |
|------|------|---------------|--------------------|----------------|
| Data Integration Engineer | _Member 1_ | Stages 01–02 | `01_data_profiling.py`, `02_data_integration.py`, mapping reports | _Add commit hash_ |
| Python Developer | _Member 2_ | Stage 03 & Tests | `03_data_cleaning.py`, `utils.py`, `tests/*.py` | _Add commit hash_ |
| Database Engineer | _Member 3_ | Stage 04 | `sql/01..03_*.sql`, `04_load_mysql.py`, FK & upsert checks | _Add commit hash_ |
| Data Analyst / BI | _Member 4_ | Stages 05–07 | `sql/04_business_analysis.sql`, `05_reconciliation_engine.py`, `dashboard/app.py` | _Add commit hash_ |
