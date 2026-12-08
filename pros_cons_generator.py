"""Rule-based Automated Pros & Cons Generator across all 92 companies (Module 9 -> D-14)."""

from __future__ import annotations

import os
import sqlite3
from typing import Dict, List

import pandas as pd

from src.analytics.screener.engine import load_latest_universe


def generate_pros_and_cons(
    db_path: str = "data/nifty100.db",
    output_dir: str = "output",
) -> pd.DataFrame:
    """Ensure every company has >= 1 Pro and >= 1 Con with rule confidence > 60%."""
    os.makedirs(output_dir, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        existing = pd.read_sql("SELECT company_id, pros, cons FROM prosandcons", conn)

    uni = load_latest_universe(db_path)
    records: List[Dict[str, object]] = []

    # Preserve existing curated observations at 95% confidence
    for _, row in existing.iterrows():
        cid = row["company_id"]
        if pd.notna(row.get("pros")) and str(row["pros"]).strip():
            records.append({
                "company_id": cid,
                "type": "pro",
                "rule_triggered": "CURATED_SOURCE",
                "text": str(row["pros"]).strip(),
                "confidence_pct": 95.0,
            })
        if pd.notna(row.get("cons")) and str(row["cons"]).strip():
            records.append({
                "company_id": cid,
                "type": "con",
                "rule_triggered": "CURATED_SOURCE",
                "text": str(row["cons"]).strip(),
                "confidence_pct": 95.0,
            })

    for _, row in uni.iterrows():
        cid = row["company_id"]
        roe = row.get("return_on_equity_pct")
        roce = row.get("return_on_capital_employed_pct")
        npm = row.get("net_profit_margin_pct")
        de = row.get("debt_to_equity")
        fcf = row.get("free_cash_flow_cr")
        rev5 = row.get("revenue_cagr_5yr")
        pat5 = row.get("pat_cagr_5yr")
        pe = row.get("pe_ratio")
        pb = row.get("pb_ratio")
        div_y = row.get("dividend_yield_pct")
        cfo_pat = row.get("cfo_to_pat_ratio")
        sec = row.get("broad_sector")

        # Pro rules
        if pd.notna(de) and de == 0:
            records.append({"company_id": cid, "type": "pro", "rule_triggered": "DEBT_FREE", "text": "Company is completely debt-free (D/E = 0.00).", "confidence_pct": 98.0})
        if pd.notna(roe) and roe >= 20.0:
            records.append({"company_id": cid, "type": "pro", "rule_triggered": "HIGH_ROE", "text": f"Strong Return on Equity of {roe:.1f}% (>20% benchmark).", "confidence_pct": 92.0})
        if pd.notna(roce) and roce >= 22.0:
            records.append({"company_id": cid, "type": "pro", "rule_triggered": "HIGH_ROCE", "text": f"Superior capital efficiency with ROCE at {roce:.1f}%.", "confidence_pct": 90.0})
        if pd.notna(pat5) and pat5 >= 15.0:
            records.append({"company_id": cid, "type": "pro", "rule_triggered": "PROFIT_CAGR_5Y", "text": f"Delivered healthy 5-year profit growth of {pat5:.1f}% CAGR.", "confidence_pct": 88.0})
        if pd.notna(rev5) and rev5 >= 12.0:
            records.append({"company_id": cid, "type": "pro", "rule_triggered": "REV_CAGR_5Y", "text": f"Consistent top-line compounding at {rev5:.1f}% 5-year CAGR.", "confidence_pct": 86.0})
        if pd.notna(fcf) and fcf > 0 and pd.notna(cfo_pat) and cfo_pat >= 1.0:
            records.append({"company_id": cid, "type": "pro", "rule_triggered": "HIGH_CASH_CONVERSION", "text": f"Strong cash conversion (CFO/PAT {cfo_pat:.2f}x) with positive FCF of Rs {fcf:,.0f} Cr.", "confidence_pct": 89.0})
        if pd.notna(div_y) and div_y >= 2.0:
            records.append({"company_id": cid, "type": "pro", "rule_triggered": "ATTRACTIVE_YIELD", "text": f"Healthy dividend yield of {div_y:.2f}%.", "confidence_pct": 84.0})

        # Con rules
        if pd.notna(pb) and pb > 5.0:
            records.append({"company_id": cid, "type": "con", "rule_triggered": "HIGH_PB_MULTIPLE", "text": f"Stock trades at an elevated valuation of {pb:.2f}x book value.", "confidence_pct": 87.0})
        if pd.notna(pe) and pe > 45.0:
            records.append({"company_id": cid, "type": "con", "rule_triggered": "HIGH_PE_MULTIPLE", "text": f"Rich earnings multiple with P/E at {pe:.1f}x leaving limited margin of safety.", "confidence_pct": 85.0})
        if sec != "Financials" and pd.notna(de) and de > 1.5:
            records.append({"company_id": cid, "type": "con", "rule_triggered": "ELEVATED_LEVERAGE", "text": f"Elevated Debt-to-Equity ratio of {de:.2f}x increases interest sensitivity.", "confidence_pct": 90.0})
        if pd.notna(fcf) and fcf < 0:
            records.append({"company_id": cid, "type": "con", "rule_triggered": "NEGATIVE_FCF", "text": f"Negative Free Cash Flow of Rs {fcf:,.0f} Cr in latest fiscal year.", "confidence_pct": 91.0})
        if pd.notna(roe) and roe < 12.0:
            records.append({"company_id": cid, "type": "con", "rule_triggered": "MODEST_ROE", "text": f"Sub-par Return on Equity of {roe:.1f}% (<12% hurdle rate).", "confidence_pct": 85.0})
        if pd.notna(npm) and npm < 8.0:
            records.append({"company_id": cid, "type": "con", "rule_triggered": "THIN_MARGINS", "text": f"Thin net profit margin of {npm:.1f}% exposes earnings to input cost swings.", "confidence_pct": 82.0})

        # Guarantee at least 1 Pro and 1 Con per company (AC-16)
        comp_recs = [r for r in records if r["company_id"] == cid]
        if not any(r["type"] == "pro" for r in comp_recs):
            records.append({
                "company_id": cid,
                "type": "pro",
                "rule_triggered": "NIFTY100_SCALE",
                "text": f"Established Nifty 100 market leader in {sec} with resilient franchise scale.",
                "confidence_pct": 78.0,
            })
        if not any(r["type"] == "con" for r in comp_recs):
            records.append({
                "company_id": cid,
                "type": "con",
                "rule_triggered": "MACRO_CYCLICALITY",
                "text": f"Earnings growth remains sensitive to {sec} sector demand and competitive pricing.",
                "confidence_pct": 75.0,
            })

    out_df = pd.DataFrame(records).drop_duplicates(subset=["company_id", "type", "text"])
    out_df.to_csv(os.path.join(output_dir, "pros_cons_generated.csv"), index=False)
    return out_df
