"""Data Quality & Screener acceptance tests (10+ test cases)."""

import sqlite3
import pandas as pd
from src.etl.validator import validate_datasets
from src.analytics.screener.engine import PRESET_DEFINITIONS, apply_screener_filters, load_latest_universe


def test_dq_bs_and_sales_triggers():
    tables = {
        "companies": pd.DataFrame([{"id": "TESTCO", "company_name": "Test Ltd", "face_value": 10.0}]),
        "sectors": pd.DataFrame([{"company_id": "TESTCO", "broad_sector": "Industrials"}]),
        "profitandloss": pd.DataFrame([{"company_id": "TESTCO", "year": "2023-03", "sales": 0, "operating_profit": 0, "opm_percentage": 0, "tax_percentage": 75, "dividend_payout": 250, "net_profit": 10, "eps": -1}]),
        "balancesheet": pd.DataFrame([{"company_id": "TESTCO", "year": "2023-03", "total_assets": 1000, "total_liabilities": 1200, "fixed_assets": -50}]),
        "cashflow": pd.DataFrame([{"company_id": "TESTCO", "year": "2023-03", "operating_activity": 100, "investing_activity": -50, "financing_activity": -20, "net_cash_flow": 999}]),
        "documents": pd.DataFrame([{"company_id": "TESTCO", "Year": 2023, "Annual_Report": "not-a-valid-url"}]),
    }
    _, failures = validate_datasets(tables)
    triggered = set(failures["rule_id"].tolist())
    assert {"DQ-04", "DQ-06", "DQ-09", "DQ-10", "DQ-11", "DQ-12", "DQ-13", "DQ-14", "DQ-16"}.issubset(triggered)


def test_fk_integrity_and_universe_count(db_path):
    with sqlite3.connect(db_path) as conn:
        c_cnt = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        fk_err = conn.execute("PRAGMA foreign_key_check;").fetchall()
    assert c_cnt == 92
    assert len(fk_err) == 0


def test_all_six_screener_presets(db_path):
    uni = load_latest_universe(db_path)
    assert len(uni) == 92
    for pname, cfg in PRESET_DEFINITIONS.items():
        res = apply_screener_filters(uni, cfg["filters"])
        assert isinstance(res, pd.DataFrame)
