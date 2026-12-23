# ShopSphere – System Architecture & Database Diagram

> End-to-end architecture for the **ShopSphere E-Commerce Data Integration Platform** covering ingestion, profiling, integration, cleaning/quarantine, centralized relational storage, SQL analytics, order reconciliation, and management BI dashboards.

---

## 1. End-to-End ETL & Analytics Architecture (Mermaid)

```mermaid
flowchart TB
    subgraph SRC["1. Raw Source Systems (data/raw/)"]
        W["website_orders.csv\n(2,045 rows)"]
        M["mobile_orders.csv\n(2,045 rows)"]
        C["customers.csv\n(1,030 rows)"]
        P["products.csv\n(208 rows)"]
        CAT["mobile_item_catalog.csv\n(200 cross-walk rows)"]
        PAY["payments.csv\n(3,593 rows)"]
        DEL["deliveries.csv\n(3,570 rows)"]
    end

    subgraph ETL["2. Modular Python ETL Pipeline (src/)"]
        S1["Stage 01: Source Data Discovery\n01_data_profiling.py"]
        S2["Stage 02: Data Mapping & Integration\n02_data_integration.py\n• Canonical order_id (ORD-WEB / ORD-MOB)\n• Mobile → Customer ID (no name-only merge)\n• ITEM501 → PROD101 cross-walk"]
        S3["Stage 03: Cleaning & Transformation\n03_data_cleaning.py\n• Deduplication by business key\n• Date YYYY-MM-DD & Mobile 10-digit norm\n• Numeric & status standardization"]
    end

    subgraph QUAR["Audit Quarantine"]
        REJ["data/processed/rejected/*.csv\n(505 total rejected rows preserved)"]
        ORPH["Orphan Payments (90) & Deliveries (53)\n(kept in cleaned_*.csv for reconciliation)"]
    end

    subgraph DB["3. Central Relational Database (Stage 04)"]
        MYSQL["ShopSphere_Ecommerce_DB\nMySQL 8 InnoDB (sql/01..03_*.sql)\n+ SQLite Dev Fallback\n• Customers (1,000)\n• Products (200)\n• Orders (3,708)\n• Order_Items (3,708)\n• Payments (3,458)\n• Deliveries (3,477)"]
    end

    subgraph BI["4. Analytics, Reconciliation & BI (Stages 05–07)"]
        S5["Stage 05: Business Analysis\n04_business_analysis.sql (18 Queries)\n→ business_analysis_report.xlsx\n→ reports/charts/*.png"]
        S6["Stage 06: Order Reconciliation Engine\n05_reconciliation_engine.py (6 Rules)\n→ 694 flagged issues (read-only audit)\n→ order_reconciliation_report.xlsx / .csv"]
        S7["Stage 07: Management Dashboard\n• Excel Dashboard (.xlsx)\n• Streamlit + Plotly App (dashboard/app.py)\n• Power BI Theme (.json)"]
    end

    SRC --> S1
    W & M & C & P & CAT --> S2
    S2 --> S3
    PAY & DEL --> S3
    S3 -.->|"Duplicates & Invalid Refs"| REJ
    S3 -.->|"FK Orphans"| ORPH
    S3 -->|"Cleaned Data"| MYSQL
    MYSQL --> S5
    S3 --> S6
    ORPH --> S6
    MYSQL --> S7
    S6 --> S7
```

---

## 2. Visual Architecture Diagram (PNG)

![ShopSphere Architecture Diagram](architecture_diagram.png)

---

## 3. Central Database Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places (1:N)"
    ORDERS ||--|{ ORDER_ITEMS : "contains (1:N)"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered in (1:N)"
    ORDERS ||--o{ PAYMENTS : "paid via (1:N)"
    ORDERS ||--o{ DELIVERIES : "fulfilled by (1:N)"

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
        varchar source_system
    }

    PRODUCTS {
        varchar product_id PK
        varchar product_name
        varchar category
        varchar brand
        decimal unit_price
        int stock_quantity
        varchar source_system
    }

    ORDERS {
        varchar order_id PK
        enum source_system "WEBSITE | MOBILE"
        varchar source_order_id "UNIQUE w/ source_system"
        varchar customer_id FK
        date order_date
        decimal order_amount
        varchar order_status
        varchar order_status_raw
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
        decimal expected_order_amount
        decimal amount_diff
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

---

## 4. Stage-by-Stage Data Flow Summary

| Stage | Script | Key Inputs | Key Outputs |
|-------|--------|------------|-------------|
| 00 – Generate | `src/generate_datasets.py` | Fixed seed `42` | 7 CSV files in `data/raw/` |
| 01 – Profile | `src/01_data_profiling.py` | `data/raw/*.csv` | `reports/source_data_profiling_report.xlsx` & `.csv` |
| 02 – Integrate | `src/02_data_integration.py` | Raw Orders, Customers, Products, Catalog | `unified_orders.csv`, `product_mapping.csv`, `customer_mapping.csv`, `data_mapping_report.xlsx` |
| 03 – Clean | `src/03_data_cleaning.py` | `unified_orders.csv` + Raw Master/Txn CSVs | `cleaned_*.csv`, `rejected/*.csv`, `data_quality_report.xlsx` |
| 04 – Load DB | `src/04_load_mysql.py` + `sql/01..03_*.sql` | `cleaned_*.csv` | `ShopSphere_Ecommerce_DB` (MySQL 8 / SQLite fallback) |
| 05 – Analyze | `src/business_analysis.py` + `sql/04_*.sql` | `ShopSphere_Ecommerce_DB` | `business_analysis_report.xlsx`, `reports/charts/*.png` |
| 06 – Reconcile | `src/05_reconciliation_engine.py` | `cleaned_orders/payments/deliveries.csv` | `order_reconciliation_report.xlsx` & `.csv` |
| 07 – Dashboard | `dashboard/app.py` + `build_management_dashboard_deliverables.py` | DB / `cleaned_*.csv` + Reconciliation CSV | `ShopSphere_Management_Dashboard.xlsx`, `dashboard_page*.png`, `shopsphere_powerbi_theme.json`, Streamlit App |
