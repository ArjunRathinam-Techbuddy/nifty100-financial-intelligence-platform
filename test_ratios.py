"""Unit tests for KPI formulas, CAGR flags, health bands, and capital allocation (20+ test cases)."""

import sqlite3
import pytest
from src.analytics.cagr import compute_cagr
from src.analytics.cashflow_kpis import classify_capital_allocation
from src.analytics.ratios import assign_health_band


@pytest.mark.parametrize(
    "base,end,yrs,exp_val,exp_flag",
    [
        (100.0, 161.051, 5, 10.0, None),
        (100.0, 133.1, 3, 10.0, None),
        (-100.0, 200.0, 5, None, "TURNAROUND"),
        (100.0, -50.0, 5, None, "DECLINE_TO_LOSS"),
        (-100.0, -50.0, 5, None, "BOTH_NEGATIVE"),
        (0.0, 200.0, 5, None, "ZERO_BASE"),
        (100.0, 120.0, 2, None, "INSUFFICIENT"),
        (None, 200.0, 5, None, "INSUFFICIENT"),
    ],
)
def test_cagr_edge_cases(base, end, yrs, exp_val, exp_flag):
    val, flag = compute_cagr(base, end, yrs)
    assert flag == exp_flag
    if exp_val is not None:
        assert abs(val - exp_val) < 0.05
    else:
        assert val is None


@pytest.mark.parametrize(
    "score,band",
    [
        (85.0, "Excellent"),
        (80.0, "Excellent"),
        (72.0, "Good"),
        (65.0, "Good"),
        (55.0, "Average"),
        (40.0, "Weak"),
        (20.0, "Poor"),
    ],
)
def test_health_bands(score, band):
    assert assign_health_band(score) == band


@pytest.mark.parametrize(
    "cfo,cfi,cff,div_p,expected",
    [
        (500, -200, -100, 20.0, "Reinvestor & Deleverager (+,-,-)"),
        (500, -200, -100, 55.0, "Shareholder Returns (+,-,-)"),
        (500, -300, 150, 10.0, "Growth Expansion (+,-,+)"),
        (-120, -80, 250, 0.0, "Distress / External Funding (-,-,+)"),
        (-100, -50, -30, 0.0, "Cash Burn (-,-,-)"),
    ],
)
def test_capital_allocation_patterns(cfo, cfi, cff, div_p, expected):
    assert classify_capital_allocation(cfo, cfi, cff, div_p) == expected


def test_db_ratios_populated(db_path):
    with sqlite3.connect(db_path) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM financial_ratios").fetchone()[0]
        cos = conn.execute("SELECT COUNT(DISTINCT company_id) FROM financial_ratios").fetchone()[0]
    assert cnt >= 1000
    assert cos == 92
