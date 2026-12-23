"""Stage 04 – Central Database Schema Deployment & Idempotent Data Loader.

Deploys ShopSphere_Ecommerce_DB (MySQL 8 production scripts in sql/*.sql) and loads
cleaned datasets using SQLAlchemy with duplicate prevention, incremental upsert
support (Test Case 07), foreign key validation, and record count reconciliation.

If MySQL is unavailable or unconfigured, falls back cleanly to a local SQLite
development database with PRAGMA foreign_keys = ON without modifying the MySQL
production SQL scripts.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import config
from src.utils import get_db_engine, get_mysql_url, get_sqlite_url


# SQLite-equivalent DDL for local development fallback ONLY (mirrors sql/02_create_tables.sql)
SQLITE_DDL_STATEMENTS = [
    "PRAGMA foreign_keys = ON;",
    """
    CREATE TABLE IF NOT EXISTS Customers (
        customer_id        TEXT PRIMARY KEY,
        customer_name      TEXT NOT NULL,
        email              TEXT,
        mobile_number      TEXT,
        city               TEXT NOT NULL DEFAULT 'Unknown',
        registration_date  TEXT,
        mobile_valid       INTEGER NOT NULL DEFAULT 1,
        email_valid        INTEGER NOT NULL DEFAULT 1,
        data_quality_flag  TEXT NOT NULL DEFAULT 'VALID',
        source_system      TEXT NOT NULL DEFAULT 'CUSTOMER_MASTER'
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS Products (
        product_id      TEXT PRIMARY KEY,
        product_name    TEXT NOT NULL,
        category        TEXT NOT NULL,
        brand           TEXT NOT NULL DEFAULT 'Unbranded',
        unit_price      REAL NOT NULL CHECK (unit_price > 0),
        stock_quantity  INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
        source_system   TEXT NOT NULL DEFAULT 'PRODUCT_MASTER'
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS Orders (
        order_id          TEXT PRIMARY KEY,
        source_system     TEXT NOT NULL CHECK (source_system IN ('WEBSITE', 'MOBILE')),
        source_order_id   TEXT NOT NULL,
        customer_id       TEXT NOT NULL,
        order_date        TEXT NOT NULL,
        order_amount      REAL NOT NULL CHECK (order_amount > 0),
        order_status      TEXT NOT NULL,
        order_status_raw  TEXT,
        UNIQUE (source_system, source_order_id),
        FOREIGN KEY (customer_id) REFERENCES Customers (customer_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS Order_Items (
        order_item_id        TEXT PRIMARY KEY,
        order_id             TEXT NOT NULL,
        product_id           TEXT NOT NULL,
        source_product_code  TEXT NOT NULL,
        quantity             INTEGER NOT NULL CHECK (quantity > 0),
        unit_price           REAL NOT NULL CHECK (unit_price > 0),
        line_total           REAL NOT NULL CHECK (line_total > 0),
        UNIQUE (order_id, product_id),
        FOREIGN KEY (order_id) REFERENCES Orders (order_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES Products (product_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS Payments (
        payment_id               TEXT PRIMARY KEY,
        order_id                 TEXT NOT NULL,
        order_reference_raw      TEXT NOT NULL,
        payment_date             TEXT,
        payment_method           TEXT NOT NULL,
        payment_amount           REAL NOT NULL CHECK (payment_amount >= 0),
        payment_status           TEXT NOT NULL,
        expected_order_amount    REAL,
        amount_diff              REAL,
        payment_validation_flag  TEXT NOT NULL DEFAULT 'OK',
        FOREIGN KEY (order_id) REFERENCES Orders (order_id)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS Deliveries (
        delivery_id          TEXT PRIMARY KEY,
        order_id             TEXT NOT NULL,
        order_reference_raw  TEXT NOT NULL,
        courier_partner      TEXT NOT NULL,
        dispatch_date        TEXT,
        delivery_date        TEXT,
        delivery_status      TEXT NOT NULL,
        FOREIGN KEY (order_id) REFERENCES Orders (order_id)
    );
    """,
    # Indexes matching sql/03_create_indexes.sql
    "CREATE INDEX IF NOT EXISTS idx_customers_mobile ON Customers (mobile_number);",
    "CREATE INDEX IF NOT EXISTS idx_customers_city ON Customers (city);",
    "CREATE INDEX IF NOT EXISTS idx_products_category ON Products (category);",
    "CREATE INDEX IF NOT EXISTS idx_products_stock ON Products (stock_quantity);",
    "CREATE INDEX IF NOT EXISTS idx_orders_customer ON Orders (customer_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_date ON Orders (order_date);",
    "CREATE INDEX IF NOT EXISTS idx_orders_status ON Orders (order_status);",
    "CREATE INDEX IF NOT EXISTS idx_order_items_order ON Order_Items (order_id);",
    "CREATE INDEX IF NOT EXISTS idx_order_items_product ON Order_Items (product_id);",
    "CREATE INDEX IF NOT EXISTS idx_payments_order ON Payments (order_id);",
    "CREATE INDEX IF NOT EXISTS idx_payments_status ON Payments (payment_status);",
    "CREATE INDEX IF NOT EXISTS idx_deliveries_order ON Deliveries (order_id);",
    "CREATE INDEX IF NOT EXISTS idx_deliveries_status ON Deliveries (delivery_status);",
]


def _execute_sql_file(engine: Engine, sql_path: Path) -> None:
    """Execute semicolon-separated SQL statements from a file safely."""
    content = sql_path.read_text(encoding="utf-8")
    # Remove single-line comments
    lines = [ln for ln in content.splitlines() if not ln.strip().startswith("--")]
    cleaned_sql = "\n".join(lines)
    statements = [stmt.strip() for stmt in cleaned_sql.split(";") if stmt.strip()]

    with engine.begin() as conn:
        for stmt in statements:
            try:
                conn.execute(text(stmt))
            except Exception as exc:
                # Ignore duplicate index errors when re-running idempotently on MySQL
                if "Duplicate key name" in str(exc) or "1061" in str(exc):
                    continue
                raise


def initialize_database(prefer_backend: Optional[str] = None, sqlite_path: Optional[Path] = None) -> tuple[Engine, str]:
    """Initialize schema in MySQL (preferred) or SQLite dev fallback."""
    if sqlite_path is not None:
        engine = create_engine(get_sqlite_url(sqlite_path), future=True)
        with engine.begin() as conn:
            for stmt in SQLITE_DDL_STATEMENTS:
                conn.execute(text(stmt))
        return engine, "sqlite"

    try:
        if (prefer_backend or config.DB_BACKEND) in {"mysql", "auto"} and config.MYSQL_PASSWORD:
            # First create database if missing on MySQL server
            bootstrap = create_engine(get_mysql_url(include_db=False), pool_pre_ping=True, connect_args={"connect_timeout": 3})
            _execute_sql_file(bootstrap, config.SQL_DIR / "01_create_database.sql")
            bootstrap.dispose()

            engine = create_engine(get_mysql_url(include_db=True), pool_pre_ping=True)
            _execute_sql_file(engine, config.SQL_DIR / "02_create_tables.sql")
            _execute_sql_file(engine, config.SQL_DIR / "03_create_indexes.sql")
            return engine, "mysql"
    except Exception as exc:
        if (prefer_backend or config.DB_BACKEND) == "mysql":
            raise RuntimeError(f"MySQL initialization failed: {exc}") from exc
        print(f"[INFO] MySQL unavailable ({exc}). Using SQLite dev fallback.")

    engine, backend = get_db_engine(prefer_backend="sqlite")
    with engine.begin() as conn:
        for stmt in SQLITE_DDL_STATEMENTS:
            conn.execute(text(stmt))
    return engine, backend


def upsert_dataframe(
    engine: Engine,
    backend: str,
    table_name: str,
    df: pd.DataFrame,
    pk_col: str,
    update_cols: Optional[list[str]] = None,
) -> dict[str, int]:
    """Insert new rows or update changed rows idempotently (supports Test Cases 03 & 07).

    Returns counts: {'inserted': x, 'updated': y, 'unchanged': z}.
    """
    if df.empty:
        return {"inserted": 0, "updated": 0, "unchanged": 0}

    cols = list(df.columns)
    upd_cols = update_cols if update_cols is not None else [c for c in cols if c != pk_col]

    # Normalize NaN -> None for SQL binding
    records = [{k: (None if pd.isna(v) else v) for k, v in row.items()} for row in df.to_dict(orient="records")]

    with engine.begin() as conn:
        if backend == "sqlite":
            conn.execute(text("PRAGMA foreign_keys = ON;"))

        # Check existing PKs & current values for accurate incremental stats
        existing_df = pd.read_sql(text(f"SELECT {', '.join(cols)} FROM {table_name}"), conn)
        existing_map = {}
        if not existing_df.empty:
            for row in existing_df.where(pd.notna(existing_df), None).to_dict(orient="records"):
                existing_map[str(row[pk_col])] = row

        inserted = 0
        updated = 0
        unchanged = 0

        placeholders = ", ".join(f":{c}" for c in cols)
        col_list = ", ".join(cols)

        if backend == "mysql":
            set_clause = ", ".join(f"{c} = VALUES({c})" for c in upd_cols)
            upsert_sql = text(
                f"INSERT INTO {table_name} ({col_list}) VALUES ({placeholders}) "
                f"ON DUPLICATE KEY UPDATE {set_clause}"
            )
        else:
            set_clause = ", ".join(f"{c} = excluded.{c}" for c in upd_cols)
            upsert_sql = text(
                f"INSERT INTO {table_name} ({col_list}) VALUES ({placeholders}) "
                f"ON CONFLICT({pk_col}) DO UPDATE SET {set_clause}"
            )

        to_write = []
        for rec in records:
            key = str(rec[pk_col])
            if key not in existing_map:
                inserted += 1
                to_write.append(rec)
            else:
                old = existing_map[key]
                changed = False
                for c in upd_cols:
                    ov, nv = old.get(c), rec.get(c)
                    ov_null = ov is None or (isinstance(ov, float) and pd.isna(ov))
                    nv_null = nv is None or (isinstance(nv, float) and pd.isna(nv))
                    if ov_null and nv_null:
                        continue
                    if ov_null != nv_null:
                        changed = True
                        break
                    if isinstance(ov, (int, float)) and isinstance(nv, (int, float)):
                        if abs(float(ov) - float(nv)) > 1e-6:
                            changed = True
                            break
                    elif str(ov) != str(nv):
                        changed = True
                        break
                if changed:
                    updated += 1
                    to_write.append(rec)
                else:
                    unchanged += 1

        if to_write:
            conn.execute(upsert_sql, to_write)

    return {"inserted": inserted, "updated": updated, "unchanged": unchanged}


def validate_database(engine: Engine, backend: str) -> pd.DataFrame:
    """Validate table row counts and foreign key integrity."""
    tables = ["Customers", "Products", "Orders", "Order_Items", "Payments", "Deliveries"]
    checks = []
    with engine.connect() as conn:
        for tbl in tables:
            cnt = conn.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one()
            checks.append({"table_name": tbl, "row_count": int(cnt)})

        # Foreign key integrity checks (should all be 0)
        fk_checks = {
            "Orders -> Customers orphans": "SELECT COUNT(*) FROM Orders o LEFT JOIN Customers c ON o.customer_id = c.customer_id WHERE c.customer_id IS NULL",
            "Order_Items -> Orders orphans": "SELECT COUNT(*) FROM Order_Items oi LEFT JOIN Orders o ON oi.order_id = o.order_id WHERE o.order_id IS NULL",
            "Order_Items -> Products orphans": "SELECT COUNT(*) FROM Order_Items oi LEFT JOIN Products p ON oi.product_id = p.product_id WHERE p.product_id IS NULL",
            "Payments -> Orders orphans": "SELECT COUNT(*) FROM Payments pm LEFT JOIN Orders o ON pm.order_id = o.order_id WHERE o.order_id IS NULL",
            "Deliveries -> Orders orphans": "SELECT COUNT(*) FROM Deliveries d LEFT JOIN Orders o ON d.order_id = o.order_id WHERE o.order_id IS NULL",
        }
        print("\nForeign Key Integrity Validation:")
        for label, sql in fk_checks.items():
            orphans = int(conn.execute(text(sql)).scalar_one())
            status = "PASS" if orphans == 0 else "FAIL"
            print(f"  [{status}] {label}: {orphans}")

    return pd.DataFrame(checks)


def load_all_cleaned_data(prefer_backend: Optional[str] = None) -> tuple[str, pd.DataFrame]:
    """Load all cleaned CSV datasets into the central database idempotently."""
    print("=" * 72)
    print("STAGE 04 – CENTRAL DATABASE DEVELOPMENT & DATA LOADING")
    print("=" * 72)

    engine, backend = initialize_database(prefer_backend=prefer_backend)
    print(f"[CONNECTED] Backend: {backend.upper()}")

    customers = pd.read_csv(config.PROCESSED_FILES["cleaned_customers"])
    customers["mobile_valid"] = customers["mobile_valid"].astype(int)
    customers["email_valid"] = customers["email_valid"].astype(int)
    customers = customers[[
        "customer_id", "customer_name", "email", "mobile_number", "city",
        "registration_date", "mobile_valid", "email_valid", "data_quality_flag", "source_system",
    ]]

    products = pd.read_csv(config.PROCESSED_FILES["cleaned_products"])[[
        "product_id", "product_name", "category", "brand", "unit_price", "stock_quantity", "source_system",
    ]]

    orders = pd.read_csv(config.PROCESSED_FILES["cleaned_orders"])[[
        "order_id", "source_system", "source_order_id", "customer_id",
        "order_date", "order_amount", "order_status", "order_status_raw",
    ]]

    order_items = pd.read_csv(config.PROCESSED_FILES["cleaned_order_items"])[[
        "order_item_id", "order_id", "product_id", "source_product_code",
        "quantity", "unit_price", "line_total",
    ]]

    # Filter ONLY FK-valid payments & deliveries for relational table loading;
    # orphan payments/deliveries remain preserved in cleaned_*.csv and flagged by Stage 06!
    all_payments = pd.read_csv(config.PROCESSED_FILES["cleaned_payments"])
    payments = all_payments[~all_payments["is_orphan_payment"]].drop(
        columns=["is_orphan_payment"]
    )[[
        "payment_id", "order_id", "order_reference_raw", "payment_date", "payment_method",
        "payment_amount", "payment_status", "expected_order_amount", "amount_diff", "payment_validation_flag",
    ]]

    all_deliveries = pd.read_csv(config.PROCESSED_FILES["cleaned_deliveries"])
    deliveries = all_deliveries[~all_deliveries["is_orphan_delivery"]].drop(
        columns=["is_orphan_delivery"]
    )[[
        "delivery_id", "order_id", "order_reference_raw", "courier_partner",
        "dispatch_date", "delivery_date", "delivery_status",
    ]]

    load_plan = [
        ("Customers", customers, "customer_id"),
        ("Products", products, "product_id"),
        ("Orders", orders, "order_id"),
        ("Order_Items", order_items, "order_item_id"),
        ("Payments", payments, "payment_id"),
        ("Deliveries", deliveries, "delivery_id"),
    ]

    print("\nIncremental Upsert Summary:")
    for table, df, pk in load_plan:
        stats = upsert_dataframe(engine, backend, table, df, pk)
        print(
            f"  - {table:<12}: inserted={stats['inserted']:,}, "
            f"updated={stats['updated']:,}, unchanged={stats['unchanged']:,}"
        )

    counts_df = validate_database(engine, backend)
    print("\nFinal Table Record Counts:")
    print(counts_df.to_string(index=False))

    orphan_pay_cnt = int(all_payments["is_orphan_payment"].sum())
    orphan_del_cnt = int(all_deliveries["is_orphan_delivery"].sum())
    print(
        f"\n[NOTE] Quarantined FK-orphan records kept in CSVs for Reconciliation Engine: "
        f"{orphan_pay_cnt} orphan payments, {orphan_del_cnt} orphan deliveries."
    )
    if backend == "sqlite":
        print(f"[INFO] SQLite dev database path: {config.SQLITE_DB_PATH}")
        print("[INFO] Production MySQL 8 DDL scripts are ready in sql/01..04_*.sql")

    engine.dispose()
    return backend, counts_df


if __name__ == "__main__":
    load_all_cleaned_data()
