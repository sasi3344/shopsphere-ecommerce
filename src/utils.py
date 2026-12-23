"""Shared normalization, parsing, validation, and database utilities."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from config import config


def normalize_mobile(value: object) -> Optional[str]:
    """Normalize an Indian mobile number to 10 digits (starting with 6-9).

    Strips spaces, hyphens, parentheses, leading '+91', '91', or '0'.
    Returns None if the resulting number is not a valid 10-digit Indian mobile number.
    """
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    raw = str(value).strip()
    if not raw or raw.lower() in {"nan", "none", "null", "n/a", "na", "invalid"}:
        return None

    # Reject strings containing letters (other than harmless whitespace/punctuation)
    if re.search(r"[A-Za-z]", raw):
        return None

    digits = re.sub(r"\D", "", raw)
    # Remove trailing decimal .0 if float-converted
    if raw.endswith(".0") and len(digits) == 11:
        digits = digits[:-1]

    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]

    if len(digits) == 10 and digits[0] in {"6", "7", "8", "9"}:
        return digits
    return None


def is_valid_email(value: object) -> bool:
    """Validate basic email structure."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return False
    s = str(value).strip()
    return bool(re.match(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$", s))


def parse_flexible_date(value: object) -> Optional[str]:
    """Parse mixed date formats into ISO YYYY-MM-DD format.

    Returns None for empty or unparseable values.
    """
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    s = str(value).strip()
    if not s or s.lower() in {"nan", "nat", "none", "null", "n/a", "na"}:
        return None

    # Explicit formats ordered to handle unambiguous Indian DD/MM/YYYY formats cleanly
    known_formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y-%m-%d %H:%M:%S",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d %b %Y",
        "%d-%b-%Y",
        "%d %B %Y",
        "%b %d, %Y",
        "%m/%d/%Y",
        "%d.%m.%Y",
    ]
    for fmt in known_formats:
        try:
            dt = datetime.strptime(s, fmt)
            if 2000 <= dt.year <= 2030:
                return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue

    # Fallback to pandas parser with dayfirst=True for Indian datasets
    parsed = pd.to_datetime(s, dayfirst=True, errors="coerce")
    if pd.isna(parsed):
        return None
    if 2000 <= parsed.year <= 2030:
        return parsed.strftime("%Y-%m-%d")
    return None


def standardize_status(value: object, mapping: dict[str, str], default: str = "UNKNOWN") -> str:
    """Standardize a status or method string using a lowercase lookup dictionary."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return default
    key = re.sub(r"\s+", " ", str(value).strip().lower())
    if not key or key in {"nan", "none", "null", "n/a", "na"}:
        return default
    return mapping.get(key, key.upper())


def standardize_order_id(raw_id: object, source_system: str) -> Optional[str]:
    """Create a globally unique canonical order_id while preserving the source prefix.

    Website IDs like 'WEB10001' or 'WEB-10001' -> 'ORD-WEB-10001'
    Mobile IDs like 'MOB20001' or 'MOB-20001'  -> 'ORD-MOB-20001'
    """
    if raw_id is None or (isinstance(raw_id, float) and np.isnan(raw_id)):
        return None
    cleaned = re.sub(r"[^A-Za-z0-9]", "", str(raw_id).strip().upper())
    if not cleaned:
        return None

    prefix = "WEB" if source_system.upper() == "WEBSITE" else "MOB"
    if cleaned.startswith("ORDWEB") or cleaned.startswith("ORDMOB"):
        return f"ORD-{cleaned[3:6]}-{cleaned[6:]}"
    if cleaned.startswith("WEB"):
        return f"ORD-WEB-{cleaned[3:]}"
    if cleaned.startswith("MOB"):
        return f"ORD-MOB-{cleaned[3:]}"
    return f"ORD-{prefix}-{cleaned}"


def extract_order_ref_key(order_ref: object) -> Optional[str]:
    """Normalize payment/delivery order_reference values into canonical order_id."""
    if order_ref is None or (isinstance(order_ref, float) and np.isnan(order_ref)):
        return None
    cleaned = re.sub(r"[^A-Za-z0-9]", "", str(order_ref).strip().upper())
    if not cleaned:
        return None
    if cleaned.startswith("ORDWEB"):
        return f"ORD-WEB-{cleaned[6:]}"
    if cleaned.startswith("ORDMOB"):
        return f"ORD-MOB-{cleaned[6:]}"
    if cleaned.startswith("WEB"):
        return f"ORD-WEB-{cleaned[3:]}"
    if cleaned.startswith("MOB"):
        return f"ORD-MOB-{cleaned[3:]}"
    return cleaned


def clean_numeric(series: pd.Series) -> pd.Series:
    """Coerce currency-formatted or messy numeric strings to float."""
    cleaned = (
        series.astype(str)
        .str.replace("₹", "", regex=False)
        .str.replace("INR", "", case=False, regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    cleaned = cleaned.replace({"": np.nan, "nan": np.nan, "None": np.nan, "null": np.nan, "N/A": np.nan})
    return pd.to_numeric(cleaned, errors="coerce")


def get_mysql_url(include_db: bool = True) -> str:
    """Build SQLAlchemy MySQL URL from environment-loaded config."""
    user = quote_plus(config.MYSQL_USER)
    password = quote_plus(config.MYSQL_PASSWORD)
    db_part = f"/{config.MYSQL_DATABASE}" if include_db else ""
    return f"mysql+pymysql://{user}:{password}@{config.MYSQL_HOST}:{config.MYSQL_PORT}{db_part}?charset=utf8mb4"


def get_sqlite_url(db_path=None) -> str:
    """Build SQLAlchemy SQLite URL for local development fallback."""
    target = db_path or config.SQLITE_DB_PATH
    return f"sqlite:///{str(target).replace(chr(92), '/')}"


def get_db_engine(prefer_backend: Optional[str] = None) -> tuple[Engine, str]:
    """Return a connected SQLAlchemy Engine and backend name ('mysql' or 'sqlite').

    Uses MySQL when DB_BACKEND=mysql (or when DB_BACKEND=auto and MySQL responds).
    Falls back cleanly to SQLite development database when MySQL is unavailable.
    """
    backend = (prefer_backend or config.DB_BACKEND or "auto").strip().lower()

    if backend in {"mysql", "auto"} and config.MYSQL_PASSWORD:
        try:
            url = get_mysql_url(include_db=True)
            engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return engine, "mysql"
        except Exception as exc:
            if backend == "mysql":
                raise RuntimeError(
                    f"Could not connect to MySQL at {config.MYSQL_HOST}:{config.MYSQL_PORT} "
                    f"({config.MYSQL_DATABASE}): {exc}"
                ) from exc

    if backend == "mysql" and not config.MYSQL_PASSWORD:
        raise RuntimeError(
            "DB_BACKEND is set to 'mysql' but MYSQL_PASSWORD is empty. "
            "Configure .env from .env.example or set DB_BACKEND=sqlite for local development."
        )

    sqlite_engine = create_engine(get_sqlite_url(), future=True)
    with sqlite_engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = ON;"))
    return sqlite_engine, "sqlite"


def autofit_excel_sheet(worksheet, df: pd.DataFrame, max_width: int = 45) -> None:
    """Apply clean header styling and auto-sized columns to an openpyxl worksheet."""
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    header_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)

    for col_idx, col_name in enumerate(df.columns, start=1):
        cell = worksheet.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        max_len = len(str(col_name))
        if not df.empty:
            sample = df.iloc[:200, col_idx - 1].astype(str).map(len).max()
            if pd.notna(sample):
                max_len = max(max_len, int(sample))
        worksheet.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 3, 12), max_width)

    worksheet.freeze_panes = "A2"
    if len(df.columns) > 0:
        worksheet.auto_filter.ref = f"A1:{get_column_letter(len(df.columns))}{len(df) + 1}"


def write_styled_excel(sheets: dict[str, pd.DataFrame], output_path) -> None:
    """Write multiple DataFrames to a professionally formatted Excel workbook."""
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_name = sheet_name[:31]
            df.to_excel(writer, sheet_name=safe_name, index=False)
            autofit_excel_sheet(writer.sheets[safe_name], df)
