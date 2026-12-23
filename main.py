"""ShopSphere E-Commerce Data Integration Platform – Master Pipeline Runner.

Executes all stages end-to-end in the required sequence:
  1. Generate/load source CSV datasets
  2. Stage 01 – Source Data Profiling
  3. Stage 02 – Data Mapping & Integration
  4. Stage 03 – Data Cleaning & Transformation
  5. Stage 04 – Central Database Load (MySQL 8 / SQLite dev fallback)
  6. Stage 05 – Business Data Analysis (18 SQL queries + Excel + Charts)
  7. Stage 06 – Order Reconciliation Engine
"""

from __future__ import annotations

import argparse
import importlib
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from config import config
from src.generate_datasets import generate_all_datasets
from src.business_analysis import run_business_analysis


def run_pipeline(regenerate_data: bool = True, prefer_backend: str | None = None) -> None:
    """Execute the full ShopSphere ETL, analytics, and reconciliation pipeline."""
    t0 = time.perf_counter()
    print("\n" + "#" * 72)
    print("#  SHOPSPHERE E-COMMERCE DATA INTEGRATION PLATFORM – FULL PIPELINE     #")
    print("#" * 72 + "\n")

    # Step 1: Generate or verify raw datasets
    if regenerate_data or not all(p.exists() for p in config.RAW_FILES.values()):
        generate_all_datasets()
    else:
        print("[SKIP] Using existing raw datasets in data/raw/")

    # Import numbered stage modules cleanly via importlib
    mod_profile = importlib.import_module("src.01_data_profiling")
    mod_integrate = importlib.import_module("src.02_data_integration")
    mod_clean = importlib.import_module("src.03_data_cleaning")
    mod_load = importlib.import_module("src.04_load_mysql")
    mod_recon = importlib.import_module("src.05_reconciliation_engine")

    # Steps 2–7
    mod_profile.run_profiling()
    mod_integrate.run_integration()
    mod_clean.run_cleaning()
    backend, _ = mod_load.load_all_cleaned_data(prefer_backend=prefer_backend)
    run_business_analysis(prefer_backend=backend)
    mod_recon.run_reconciliation()

    elapsed = time.perf_counter() - t0
    print("\n" + "#" * 72)
    print(f"#  PIPELINE COMPLETED SUCCESSFULLY in {elapsed:.2f}s (DB backend: {backend.upper():<6})     #")
    print("#" * 72)
    print("\nLaunch the interactive management dashboard with:")
    print("    streamlit run dashboard/app.py\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ShopSphere End-to-End ETL Pipeline")
    parser.add_argument(
        "--skip-generate",
        action="store_true",
        help="Reuse existing CSV datasets in data/raw/ instead of regenerating",
    )
    parser.add_argument(
        "--backend",
        choices=["auto", "mysql", "sqlite"],
        default=None,
        help="Override DB_BACKEND from .env",
    )
    args = parser.parse_args()
    run_pipeline(regenerate_data=not args.skip_generate, prefer_backend=args.backend)


if __name__ == "__main__":
    main()
