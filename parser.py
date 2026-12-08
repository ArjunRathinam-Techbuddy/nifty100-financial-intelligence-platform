"""Parser for qualitative CAGR strings in analysis.xlsx (Module 9 -> D-15)."""

from __future__ import annotations

import os
import re
import sqlite3
from typing import Dict, List

import pandas as pd

CAGR_PATTERN = re.compile(r"(\d+)\s*Years?:?\s*([+-]?\d+(?:\.\d+)?)\s*%", flags=re.IGNORECASE)


def parse_analysis_table(
    db_path: str = "data/nifty100.db",
    output_dir: str = "output",
) -> pd.DataFrame:
    """Extract structured period & percentage values from analysis table and cross-validate."""
    os.makedirs(output_dir, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        ana = pd.read_sql("SELECT * FROM analysis", conn)
        ratios = pd.read_sql(
            "SELECT company_id, year, revenue_cagr_5yr, pat_cagr_5yr, return_on_equity_pct FROM financial_ratios",
            conn,
        )

    latest_r = ratios.sort_values("year").groupby("company_id").last().to_dict(orient="index")
    records: List[Dict[str, object]] = []
    metric_cols = ["compounded_sales_growth", "compounded_profit_growth", "stock_price_cagr", "roe"]

    for _, row in ana.iterrows():
        cid = row["company_id"]
        r_ref = latest_r.get(cid, {})
        for col in metric_cols:
            raw_txt = str(row.get(col) or "").strip()
            if not raw_txt or raw_txt.lower() == "nan":
                continue
            m = CAGR_PATTERN.search(raw_txt)
            if m:
                yrs = int(m.group(1))
                val = float(m.group(2))
                computed_ref = None
                if col == "compounded_sales_growth" and yrs == 5:
                    computed_ref = r_ref.get("revenue_cagr_5yr")
                elif col == "compounded_profit_growth" and yrs == 5:
                    computed_ref = r_ref.get("pat_cagr_5yr")
                elif col == "roe":
                    computed_ref = r_ref.get("return_on_equity_pct")

                divergence_flag = (
                    1 if (computed_ref is not None and pd.notna(computed_ref) and abs(val - float(computed_ref)) > 5.0) else 0
                )
                records.append({
                    "company_id": cid,
                    "metric_type": col,
                    "period_years": yrs,
                    "value_pct": val,
                    "computed_reference_pct": round(float(computed_ref), 2) if (computed_ref is not None and pd.notna(computed_ref)) else None,
                    "divergence_gt_5pct_flag": divergence_flag,
                })

    out_df = pd.DataFrame(records)
    out_df.to_csv(os.path.join(output_dir, "analysis_parsed.csv"), index=False)
    return out_df
