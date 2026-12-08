"""Financial Ratio Engine (Module 2) + Health Score Model: computes 30+ KPIs across 92 companies."""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from src.analytics.cagr import compute_cagr
from src.analytics.cashflow_kpis import classify_capital_allocation

logger = logging.getLogger(__name__)


def winsorise_scale(series: pd.Series, invert: bool = False) -> pd.Series:
    """Winsorise at P10/P90 and linearly scale values into [0, 100]."""
    valid = series.dropna()
    if valid.empty:
        return pd.Series(50.0, index=series.index)
    p10 = float(np.percentile(valid, 10))
    p90 = float(np.percentile(valid, 90))
    if abs(p90 - p10) < 1e-9:
        return pd.Series(50.0, index=series.index).where(series.notna(), 50.0)
    clipped = series.clip(lower=p10, upper=p90)
    scaled = ((clipped - p10) / (p90 - p10)) * 100.0
    if invert:
        scaled = 100.0 - scaled
    return scaled.fillna(50.0).clip(0.0, 100.0)


def assign_health_band(score: float) -> str:
    """Map 0-100 Financial Health Score into 5 canonical bands."""
    if score >= 80.0:
        return "Excellent"
    if score >= 65.0:
        return "Good"
    if score >= 50.0:
        return "Average"
    if score >= 35.0:
        return "Weak"
    return "Poor"


def compute_all_ratios(
    db_path: str = "data/nifty100.db",
    output_dir: str = "output",
) -> pd.DataFrame:
    """Compute full time-series KPIs, CAGRs, capital allocation, and 0-100 health scores."""
    os.makedirs(output_dir, exist_ok=True)
    edge_logs: List[str] = []

    with sqlite3.connect(db_path) as conn:
        companies = pd.read_sql("SELECT id, face_value FROM companies", conn)
        pl = pd.read_sql("SELECT * FROM profitandloss", conn)
        bs = pd.read_sql("SELECT * FROM balancesheet", conn)
        cf = pd.read_sql("SELECT * FROM cashflow", conn)
        sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
        mcap = pd.read_sql("SELECT company_id, year, market_cap_crore FROM market_cap", conn)

    # Outer merge annual statements per (company_id, year)
    df = pd.merge(pl, bs, on=["company_id", "year"], how="outer", suffixes=("_pl", "_bs"))
    df = pd.merge(df, cf, on=["company_id", "year"], how="outer")
    df = pd.merge(df, companies.rename(columns={"id": "company_id"}), on="company_id", how="left")
    df = pd.merge(df, sectors, on="company_id", how="left")

    # Map calendar year from YYYY-MM to join market_cap
    df["cal_year"] = df["year"].astype(str).str.slice(0, 4).astype(int)
    df = pd.merge(df, mcap, left_on=["company_id", "cal_year"], right_on=["company_id", "year"], how="left", suffixes=("", "_mcap"))
    if "year_mcap" in df.columns:
        df = df.drop(columns=["year_mcap"])

    df = df.sort_values(["company_id", "year"]).reset_index(drop=True)

    rows: List[Dict[str, object]] = []
    cap_alloc_rows: List[Dict[str, object]] = []

    for cid, grp in df.groupby("company_id", sort=True):
        grp = grp.sort_values("year").reset_index(drop=True)
        n_rows = len(grp)
        fcf_history: List[Optional[float]] = []

        for idx, r in grp.iterrows():
            yr = r["year"]
            sector = r.get("broad_sector") or "Other"
            is_fin = sector == "Financials"

            sales = r.get("sales")
            op_profit = r.get("operating_profit")
            dep = r.get("depreciation") if pd.notna(r.get("depreciation")) else 0.0
            other_inc = r.get("other_income") if pd.notna(r.get("other_income")) else 0.0
            interest = r.get("interest")
            net_profit = r.get("net_profit")
            eps = r.get("eps")
            div_payout = r.get("dividend_payout")

            eq_cap = r.get("equity_capital") if pd.notna(r.get("equity_capital")) else 0.0
            reserves = r.get("reserves") if pd.notna(r.get("reserves")) else 0.0
            total_equity = eq_cap + reserves
            borrowings = r.get("borrowings") if pd.notna(r.get("borrowings")) else 0.0
            other_liab = r.get("other_liabilities") if pd.notna(r.get("other_liabilities")) else 0.0
            fixed_assets = r.get("fixed_assets")
            investments = r.get("investments") if pd.notna(r.get("investments")) else 0.0
            other_asset = r.get("other_asset") if pd.notna(r.get("other_asset")) else 0.0
            total_assets = r.get("total_assets")
            face_val = r.get("face_value") if pd.notna(r.get("face_value")) and r.get("face_value") > 0 else 10.0

            cfo = r.get("operating_activity")
            cfi = r.get("investing_activity")
            cff = r.get("financing_activity")
            mkt_cap = r.get("market_cap_crore")

            # Profitability
            npm = (net_profit / sales * 100.0) if (pd.notna(sales) and sales != 0 and pd.notna(net_profit)) else None
            opm = (op_profit / sales * 100.0) if (pd.notna(sales) and sales != 0 and pd.notna(op_profit)) else None
            ebit = (op_profit - dep) if pd.notna(op_profit) else None
            ebit_margin = (ebit / sales * 100.0) if (pd.notna(sales) and sales != 0 and ebit is not None) else None

            if total_equity > 0 and pd.notna(net_profit):
                roe = (net_profit / total_equity) * 100.0
            else:
                roe = None
                if pd.notna(net_profit):
                    edge_logs.append(f"{cid} {yr}: ROE=None due to non-positive equity ({total_equity:.2f})")

            cap_emp = total_equity + borrowings
            roce = (ebit / cap_emp * 100.0) if (ebit is not None and cap_emp > 0) else None
            roa = (net_profit / total_assets * 100.0) if (pd.notna(total_assets) and total_assets > 0 and pd.notna(net_profit)) else None

            # Leverage
            if total_equity > 0:
                de_ratio = round(borrowings / total_equity, 4)
            else:
                de_ratio = None
            if borrowings == 0:
                de_ratio = 0.0

            if pd.isna(interest) or interest <= 0:
                icr = None
                icr_label = "Debt Free"
                edge_logs.append(f"{cid} {yr}: ICR substituted with 'Debt Free' (interest={interest})")
            else:
                num_icr = (op_profit if pd.notna(op_profit) else 0.0) + other_inc
                icr = round(num_icr / interest, 2)
                icr_label = f"{icr:.2f}x"

            net_debt = borrowings - investments
            net_debt_ebitda = round(net_debt / op_profit, 2) if (pd.notna(op_profit) and op_profit > 0) else None

            # Efficiency
            asset_turn = round(sales / total_assets, 4) if (pd.notna(sales) and pd.notna(total_assets) and total_assets > 0) else None
            fixed_asset_turn = round(sales / fixed_assets, 4) if (pd.notna(sales) and pd.notna(fixed_assets) and fixed_assets > 0) else None
            wc_days = round(((other_asset - other_liab) / sales) * 365.0, 1) if (pd.notna(sales) and sales > 0) else None

            # Cash Flow
            fcf = (cfo + cfi) if (pd.notna(cfo) and pd.notna(cfi)) else None
            fcf_history.append(fcf)
            fcf_concern = 1 if (len(fcf_history) >= 3 and all(x is not None and x < 0 for x in fcf_history[-3:])) else 0
            cfo_pat = round(cfo / net_profit, 2) if (pd.notna(cfo) and pd.notna(net_profit) and net_profit != 0) else None
            capex = abs(cfi) if pd.notna(cfi) else None
            capex_int = round((capex / sales) * 100.0, 2) if (capex is not None and pd.notna(sales) and sales > 0) else None
            fcf_conv = round((fcf / op_profit) * 100.0, 2) if (fcf is not None and pd.notna(op_profit) and op_profit > 0) else None
            fcf_yield = round((fcf / mkt_cap) * 100.0, 2) if (fcf is not None and pd.notna(mkt_cap) and mkt_cap > 0) else None

            # Per share
            shares_cr = (eq_cap / face_val) if eq_cap > 0 else None
            bvps = round(total_equity / shares_cr, 2) if (shares_cr and shares_cr > 0) else None

            # CAGRs (3yr, 5yr, 10yr lookback)
            rev_c3, flag_r3 = compute_cagr(grp.at[idx - 3, "sales"], sales, 3) if idx >= 3 else (None, "INSUFFICIENT")
            rev_c5, flag_r5 = compute_cagr(grp.at[idx - 5, "sales"], sales, 5) if idx >= 5 else (None, "INSUFFICIENT")
            rev_c10, _ = compute_cagr(grp.at[idx - 10, "sales"], sales, 10) if idx >= 10 else (None, "INSUFFICIENT")

            pat_c3, flag_p3 = compute_cagr(grp.at[idx - 3, "net_profit"], net_profit, 3) if idx >= 3 else (None, "INSUFFICIENT")
            pat_c5, flag_p5 = compute_cagr(grp.at[idx - 5, "net_profit"], net_profit, 5) if idx >= 5 else (None, "INSUFFICIENT")
            eps_c5, _ = compute_cagr(grp.at[idx - 5, "eps"], eps, 5) if idx >= 5 else (None, "INSUFFICIENT")

            cagr_flag = flag_p5 or flag_r5 or flag_p3 or flag_r3
            if cagr_flag == "TURNAROUND":
                edge_logs.append(f"{cid} {yr}: CAGR TURNAROUND detected")

            cap_label = classify_capital_allocation(
                cfo if pd.notna(cfo) else None,
                cfi if pd.notna(cfi) else None,
                cff if pd.notna(cff) else None,
                div_payout if pd.notna(div_payout) else None,
            )

            cap_alloc_rows.append(
                {
                    "company_id": cid,
                    "year": yr,
                    "CFO_sign": "+" if (pd.notna(cfo) and cfo >= 0) else ("-" if pd.notna(cfo) else "NA"),
                    "CFI_sign": "+" if (pd.notna(cfi) and cfi >= 0) else ("-" if pd.notna(cfi) else "NA"),
                    "CFF_sign": "+" if (pd.notna(cff) and cff >= 0) else ("-" if pd.notna(cff) else "NA"),
                    "pattern_label": cap_label,
                }
            )

            rows.append(
                {
                    "company_id": cid,
                    "year": yr,
                    "net_profit_margin_pct": round(npm, 2) if npm is not None else None,
                    "operating_profit_margin_pct": round(opm, 2) if opm is not None else None,
                    "ebit_margin_pct": round(ebit_margin, 2) if ebit_margin is not None else None,
                    "return_on_equity_pct": round(roe, 2) if roe is not None else None,
                    "return_on_capital_employed_pct": round(roce, 2) if roce is not None else None,
                    "return_on_assets_pct": round(roa, 2) if roa is not None else None,
                    "debt_to_equity": round(de_ratio, 4) if de_ratio is not None else None,
                    "interest_coverage": icr,
                    "interest_coverage_label": icr_label,
                    "net_debt_cr": round(net_debt, 2),
                    "net_debt_to_ebitda": net_debt_ebitda,
                    "asset_turnover": asset_turn,
                    "fixed_asset_turnover": fixed_asset_turn,
                    "working_capital_days": wc_days,
                    "free_cash_flow_cr": round(fcf, 2) if fcf is not None else None,
                    "cfo_to_pat_ratio": cfo_pat,
                    "capex_cr": round(capex, 2) if capex is not None else None,
                    "capex_intensity_pct": capex_int,
                    "fcf_conversion_pct": fcf_conv,
                    "fcf_yield_pct": fcf_yield,
                    "earnings_per_share": round(float(eps), 2) if pd.notna(eps) else None,
                    "book_value_per_share": bvps,
                    "dividend_payout_ratio_pct": round(float(div_payout), 2) if pd.notna(div_payout) else None,
                    "total_debt_cr": round(borrowings, 2),
                    "cash_from_operations_cr": round(float(cfo), 2) if pd.notna(cfo) else None,
                    "revenue_cagr_3yr": rev_c3,
                    "revenue_cagr_5yr": rev_c5,
                    "revenue_cagr_10yr": rev_c10,
                    "pat_cagr_3yr": pat_c3,
                    "pat_cagr_5yr": pat_c5,
                    "eps_cagr_5yr": eps_c5,
                    "cagr_flag": cagr_flag,
                    "fcf_concern_flag": fcf_concern,
                    "capital_allocation_label": cap_label,
                }
            )

    ratios_df = pd.DataFrame(rows)

    # Composite Financial Health Score (0-100) per Section 25.1 weights:
    # Profitability 35% (ROE 15%, ROCE 10%, NPM 10%)
    # Cash Quality 30% (FCF CAGR/Conversion 15%, CFO/PAT 10%, FCF>0 5%)
    # Growth 20% (Revenue CAGR 5yr 10%, PAT CAGR 5yr 10%)
    # Leverage 15% (D/E 10%, ICR 5%)
    roe_s = winsorise_scale(ratios_df["return_on_equity_pct"])
    roce_s = winsorise_scale(ratios_df["return_on_capital_employed_pct"])
    npm_s = winsorise_scale(ratios_df["net_profit_margin_pct"])

    fcf_conv_s = winsorise_scale(ratios_df["fcf_conversion_pct"])
    cfo_pat_s = winsorise_scale(ratios_df["cfo_to_pat_ratio"])
    fcf_pos_s = ratios_df["free_cash_flow_cr"].apply(lambda x: 100.0 if (pd.notna(x) and x > 0) else 0.0)

    rev_g_s = winsorise_scale(ratios_df["revenue_cagr_5yr"].fillna(ratios_df["revenue_cagr_3yr"]))
    pat_g_s = winsorise_scale(ratios_df["pat_cagr_5yr"].fillna(ratios_df["pat_cagr_3yr"]))

    def score_de(val: object) -> float:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return 60.0
        v = float(val)
        if v <= 0.0:
            return 100.0
        if v <= 0.5:
            return 85.0
        if v <= 1.0:
            return 70.0
        if v <= 2.0:
            return 50.0
        if v <= 5.0:
            return 25.0
        return 10.0

    def score_icr(row: pd.Series) -> float:
        if row.get("interest_coverage_label") == "Debt Free":
            return 100.0
        val = row.get("interest_coverage")
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return 50.0
        v = float(val)
        if v >= 10.0:
            return 100.0
        if v >= 5.0:
            return 75.0
        if v >= 3.0:
            return 50.0
        if v >= 1.5:
            return 25.0
        return 0.0

    de_s = ratios_df["debt_to_equity"].apply(score_de)
    icr_s = ratios_df.apply(score_icr, axis=1)

    comp = (
        0.15 * roe_s
        + 0.10 * roce_s
        + 0.10 * npm_s
        + 0.15 * fcf_conv_s
        + 0.10 * cfo_pat_s
        + 0.05 * fcf_pos_s
        + 0.10 * rev_g_s
        + 0.10 * pat_g_s
        + 0.10 * de_s
        + 0.05 * icr_s
    ).round(2).clip(0.0, 100.0)

    ratios_df["composite_score"] = comp
    ratios_df["health_band"] = ratios_df["composite_score"].apply(assign_health_band)

    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM financial_ratios;")
        ratios_df.to_sql("financial_ratios", conn, if_exists="append", index=False)

    pd.DataFrame(cap_alloc_rows).to_csv(os.path.join(output_dir, "capital_allocation.csv"), index=False)
    with open(os.path.join(output_dir, "ratio_edge_cases.log"), "w", encoding="utf-8") as lf:
        lf.write("\n".join(edge_logs[:500]) + "\n")

    logger.info("Populated %d rows into financial_ratios table.", len(ratios_df))
    return ratios_df


if __name__ == "__main__":
    compute_all_ratios()
