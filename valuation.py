"""Valuation & Cash Flow Intelligence Exports (Modules 6 & 7 -> D-12, D-13)."""

from __future__ import annotations

import os
import sqlite3
import pandas as pd


def generate_valuation_and_cashflow_reports(
    db_path: str = "data/nifty100.db",
    output_dir: str = "output",
) -> None:
    """Export valuation_summary.xlsx, valuation_flags.csv, cashflow_intelligence.xlsx, distress_alerts.csv."""
    os.makedirs(output_dir, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        mcap = pd.read_sql("SELECT * FROM market_cap", conn)
        ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
        sectors = pd.read_sql("SELECT company_id, broad_sector, sub_sector FROM sectors", conn)
        companies = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)

    # 5-yr median multiples
    med_5y = (
        mcap.groupby("company_id")[["pe_ratio", "pb_ratio", "ev_ebitda", "dividend_yield_pct"]]
        .median()
        .rename(columns={
            "pe_ratio": "pe_5yr_median",
            "pb_ratio": "pb_5yr_median",
            "ev_ebitda": "ev_ebitda_5yr_median",
            "dividend_yield_pct": "div_yield_5yr_median",
        })
        .reset_index()
    )
    latest_m = mcap.sort_values("year").groupby("company_id").last().reset_index()
    latest_r = ratios.sort_values("year").groupby("company_id").last().reset_index()

    val_df = (
        companies.merge(sectors, on="company_id", how="left")
        .merge(latest_m, on="company_id", how="left")
        .merge(med_5y, on="company_id", how="left")
        .merge(latest_r[["company_id", "return_on_equity_pct", "free_cash_flow_cr", "fcf_yield_pct"]], on="company_id", how="left")
    )
    sec_pe = val_df.groupby("broad_sector")["pe_ratio"].transform("median")
    val_df["sector_median_pe"] = sec_pe.round(2)

    def val_badge(row: pd.Series) -> str:
        pe = row.get("pe_ratio")
        spe = row.get("sector_median_pe")
        if pd.isna(pe) or pd.isna(spe) or spe <= 0:
            return "Fair"
        if pe > spe * 1.5:
            return "Caution"
        if pe < spe * 0.7:
            return "Discount"
        return "Fair"

    val_df["valuation_badge"] = val_df.apply(val_badge, axis=1)
    val_df.to_excel(os.path.join(output_dir, "valuation_summary.xlsx"), index=False)
    val_df[val_df["valuation_badge"].isin(["Caution", "Discount"])].to_csv(
        os.path.join(output_dir, "valuation_flags.csv"), index=False
    )

    # Cash Flow Intelligence (Module 7 -> D-13)
    cf_cols = [
        "company_id", "year", "cash_from_operations_cr", "capex_cr", "free_cash_flow_cr",
        "cfo_to_pat_ratio", "capex_intensity_pct", "fcf_conversion_pct", "fcf_yield_pct",
        "fcf_concern_flag", "capital_allocation_label", "composite_score", "health_band"
    ]
    cf_df = companies.merge(sectors, on="company_id", how="left").merge(latest_r[cf_cols], on="company_id", how="left")

    def cfo_quality_badge(val: object) -> str:
        if val is None or pd.isna(val):
            return "N/A"
        v = float(val)
        if v >= 1.0:
            return "High Quality"
        if v < 0.5:
            return "Accrual Risk"
        return "Moderate"

    cf_df["cfo_quality_badge"] = cf_df["cfo_to_pat_ratio"].apply(cfo_quality_badge)
    cf_df.to_excel(os.path.join(output_dir, "cashflow_intelligence.xlsx"), index=False)

    distress = cf_df[
        (cf_df["fcf_concern_flag"] == 1)
        | (cf_df["capital_allocation_label"].astype(str).str.contains("Distress|Burn"))
    ]
    distress.to_csv(os.path.join(output_dir, "distress_alerts.csv"), index=False)
