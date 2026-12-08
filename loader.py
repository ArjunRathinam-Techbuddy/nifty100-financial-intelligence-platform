"""ETL Pipeline Loader: ingests all 12 Excel files, validates DQ rules, and loads SQLite."""

from __future__ import annotations

import logging
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import pandas as pd

from src.etl.normaliser import clean_string_series, normalize_ticker, normalize_year
from src.etl.validator import validate_datasets

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-8s | %(message)s")
logger = logging.getLogger(__name__)

CORE_FILES = {
    "companies": ("companies.xlsx", "Companies", 1),
    "profitandloss": ("profitandloss.xlsx", "Profit & Loss", 1),
    "balancesheet": ("balancesheet.xlsx", "Balance Sheet", 1),
    "cashflow": ("cashflow.xlsx", "Cash Flow", 1),
    "analysis": ("analysis.xlsx", "Analysis", 1),
    "documents": ("documents.xlsx", "Documents", 1),
    "prosandcons": ("prosandcons.xlsx", "Pros & Cons", 1),
}

SUPPORTING_FILES = {
    "sectors": ("sectors.xlsx", "Sheet1", 0),
    "stock_prices": ("stock_prices.xlsx", "Sheet1", 0),
    "market_cap": ("market_cap.xlsx", "Sheet1", 0),
    "peer_groups": ("peer_groups.xlsx", "Sheet1", 0),
    "supporting_ratios": ("financial_ratios.xlsx", "Sheet1", 0),
}


def load_excel_table(path: Path, sheet_name: str, header: int) -> pd.DataFrame:
    """Read an Excel sheet cleanly and drop completely empty rows."""
    df = pd.read_excel(path, sheet_name=sheet_name, header=header)
    df = df.dropna(how="all").copy()
    return df


def run_etl(
    raw_dir: str = "data/raw",
    supporting_dir: str = "data/supporting",
    db_path: str = "data/nifty100.db",
    output_dir: str = "output",
    schema_path: str = "src/etl/schema.sql",
) -> pd.DataFrame:
    """Execute the full idempotent ETL pipeline and return the load audit DataFrame."""
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    audit_rows: List[Dict[str, object]] = []
    tables: Dict[str, pd.DataFrame] = {}

    # Load 7 core datasets
    for tname, (fname, sheet, hdr) in CORE_FILES.items():
        t0 = time.perf_counter()
        fpath = Path(raw_dir) / fname
        df = load_excel_table(fpath, sheet, hdr)
        rows_in = len(df)

        if tname == "companies":
            df["id"] = df["id"].apply(normalize_ticker)
            df["company_name"] = clean_string_series(df["company_name"])
            df["about_company"] = clean_string_series(df["about_company"])
            df["face_value"] = pd.to_numeric(df["face_value"], errors="coerce").fillna(10.0)
        else:
            df["company_id"] = df["company_id"].apply(normalize_ticker)

        if "year" in df.columns:
            df["year"] = df["year"].apply(normalize_year)

        if tname == "documents":
            df["Year"] = pd.to_numeric(df["Year"], errors="coerce").fillna(0).astype(int)

        tables[tname] = df
        audit_rows.append(
            {
                "table_name": tname,
                "source_file": fname,
                "rows_in": rows_in,
                "rows_out": len(df),
                "rejected": rows_in - len(df),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "runtime_s": round(time.perf_counter() - t0, 4),
            }
        )

    # Load 5 supplementary datasets
    for tname, (fname, sheet, hdr) in SUPPORTING_FILES.items():
        t0 = time.perf_counter()
        fpath = Path(supporting_dir) / fname
        df = load_excel_table(fpath, sheet, hdr)
        rows_in = len(df)
        if "company_id" in df.columns:
            df["company_id"] = df["company_id"].apply(normalize_ticker)
        if "year" in df.columns and tname == "supporting_ratios":
            df["year"] = df["year"].apply(normalize_year)
        if tname == "peer_groups":
            df["is_benchmark"] = df["is_benchmark"].apply(
                lambda x: 1 if str(x).strip().lower().startswith("true") or str(x).strip() == "1" else 0
            )
        if tname == "stock_prices":
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            df["adjusted_close"] = pd.to_numeric(df["adjusted_close"], errors="coerce").fillna(df["close_price"])
            df = df.drop_duplicates(subset=["company_id", "date"], keep="last")
        if tname == "market_cap":
            df["year"] = pd.to_numeric(df["year"], errors="coerce").astype(int)
            df = df.drop_duplicates(subset=["company_id", "year"], keep="last")

        tables[tname] = df
        audit_rows.append(
            {
                "table_name": tname,
                "source_file": fname,
                "rows_in": rows_in,
                "rows_out": len(df),
                "rejected": rows_in - len(df),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "runtime_s": round(time.perf_counter() - t0, 4),
            }
        )

    # Validate all DQ rules
    cleaned_tables, failures_df = validate_datasets(tables)
    failures_path = Path(output_dir) / "validation_failures.csv"
    failures_df.to_csv(failures_path, index=False)
    logger.info("Logged %d DQ findings to %s", len(failures_df), failures_path)

    # Write SQLite database
    with open(schema_path, "r", encoding="utf-8") as sf:
        schema_sql = sf.read()

    if os.path.exists(db_path):
        os.remove(db_path)

    db_tables = [
        "companies",
        "profitandloss",
        "balancesheet",
        "cashflow",
        "analysis",
        "documents",
        "prosandcons",
        "sectors",
        "market_cap",
        "stock_prices",
        "peer_groups",
    ]

    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql)
        for tname in db_tables:
            df = cleaned_tables[tname]
            df.to_sql(tname, conn, if_exists="append", index=False)

        fk_errors = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_errors:
            raise RuntimeError(f"Foreign key check failed: {fk_errors[:5]}")

    # Update audit rows with final loaded counts
    audit_df = pd.DataFrame(audit_rows)
    for idx, row in audit_df.iterrows():
        tname = row["table_name"]
        if tname in cleaned_tables:
            final_cnt = len(cleaned_tables[tname])
            audit_df.at[idx, "rows_out"] = final_cnt
            audit_df.at[idx, "rejected"] = int(row["rows_in"]) - final_cnt

    audit_path = Path(output_dir) / "load_audit.csv"
    audit_df.to_csv(audit_path, index=False)
    logger.info("Database successfully built at %s | Audit saved to %s", db_path, audit_path)
    return audit_df


if __name__ == "__main__":
    run_etl()
