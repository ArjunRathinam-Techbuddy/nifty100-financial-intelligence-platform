"""Investment Screener & Ranking Engine (Module 3): 18 configurable filters & 6 presets."""

from __future__ import annotations

import os
import sqlite3
from typing import Any, Dict, List, Optional

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


PRESET_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    "Quality Compounder": {
        "filters": {"min_roe": 15.0, "max_de": 1.0, "min_fcf": 0.01, "min_rev_cagr_5yr": 10.0},
        "rank_by": "composite_score",
        "ascending": False,
    },
    "Value Pick": {
        "filters": {"max_pe": 20.0, "max_pb": 3.0, "max_de": 2.0, "min_div_yield": 1.0},
        "rank_by": "fcf_yield_pct",
        "ascending": False,
    },
    "Growth Accelerator": {
        "filters": {"min_pat_cagr_5yr": 20.0, "min_rev_cagr_5yr": 15.0, "max_de": 2.0},
        "rank_by": "pat_cagr_5yr",
        "ascending": False,
    },
    "Dividend Champion": {
        "filters": {"min_div_yield": 2.0, "max_div_payout": 80.0, "min_fcf": 0.01},
        "rank_by": "dividend_yield_pct",
        "ascending": False,
    },
    "Debt-Free Blue Chip": {
        "filters": {"max_de": 0.0, "min_roe": 12.0, "min_sales": 5000.0},
        "rank_by": "return_on_equity_pct",
        "ascending": False,
    },
    "Turnaround Watch": {
        "filters": {"min_rev_cagr_3yr": 10.0, "min_fcf": 0.01},
        "rank_by": "revenue_cagr_3yr",
        "ascending": False,
    },
}


def load_latest_universe(db_path: str = "data/nifty100.db") -> pd.DataFrame:
    """Load latest annual KPIs merged with company metadata, sector, and latest market multiples."""
    with sqlite3.connect(db_path) as conn:
        query = """
        WITH latest_r AS (
            SELECT company_id, MAX(year) AS max_yr FROM financial_ratios GROUP BY company_id
        ),
        latest_m AS (
            SELECT company_id, MAX(year) AS max_myr FROM market_cap GROUP BY company_id
        )
        SELECT
            c.id AS company_id,
            c.company_name,
            s.broad_sector,
            s.sub_sector,
            s.market_cap_category,
            r.year AS fy_year,
            p.sales,
            p.operating_profit,
            p.net_profit,
            r.net_profit_margin_pct,
            r.operating_profit_margin_pct,
            r.return_on_equity_pct,
            r.return_on_capital_employed_pct,
            r.return_on_assets_pct,
            r.debt_to_equity,
            r.interest_coverage,
            r.interest_coverage_label,
            r.asset_turnover,
            r.free_cash_flow_cr,
            r.cfo_to_pat_ratio,
            r.capex_intensity_pct,
            r.fcf_conversion_pct,
            r.fcf_yield_pct,
            r.revenue_cagr_3yr,
            r.revenue_cagr_5yr,
            r.pat_cagr_3yr,
            r.pat_cagr_5yr,
            r.eps_cagr_5yr,
            r.capital_allocation_label,
            r.composite_score,
            r.health_band,
            m.market_cap_crore,
            m.enterprise_value_crore,
            m.pe_ratio,
            m.pb_ratio,
            m.ev_ebitda,
            m.dividend_yield_pct,
            r.dividend_payout_ratio_pct
        FROM companies c
        JOIN latest_r lr ON c.id = lr.company_id
        JOIN financial_ratios r ON c.id = r.company_id AND r.year = lr.max_yr
        LEFT JOIN profitandloss p ON c.id = p.company_id AND p.year = lr.max_yr
        LEFT JOIN sectors s ON c.id = s.company_id
        LEFT JOIN latest_m lm ON c.id = lm.company_id
        LEFT JOIN market_cap m ON c.id = m.company_id AND m.year = lm.max_myr
        """
        df = pd.read_sql(query, conn)

    df["sector_rank"] = (
        df.groupby("broad_sector")["composite_score"]
        .rank(ascending=False, method="min")
        .fillna(99)
        .astype(int)
    )
    return df


def apply_screener_filters(df: pd.DataFrame, filters: Dict[str, Any]) -> pd.DataFrame:
    """Apply up to 18 configurable filter criteria on the Nifty 100 universe."""
    out = df.copy()
    if filters.get("sector"):
        out = out[out["broad_sector"].str.lower() == str(filters["sector"]).lower()]
    if filters.get("min_roe") is not None:
        out = out[out["return_on_equity_pct"].notna() & (out["return_on_equity_pct"] >= float(filters["min_roe"]))]
    if filters.get("max_roe") is not None:
        out = out[out["return_on_equity_pct"].notna() & (out["return_on_equity_pct"] <= float(filters["max_roe"]))]
    if filters.get("min_roce") is not None:
        out = out[out["return_on_capital_employed_pct"].notna() & (out["return_on_capital_employed_pct"] >= float(filters["min_roce"]))]
    if filters.get("min_npm") is not None:
        out = out[out["net_profit_margin_pct"].notna() & (out["net_profit_margin_pct"] >= float(filters["min_npm"]))]
    if filters.get("min_opm") is not None:
        out = out[out["operating_profit_margin_pct"].notna() & (out["operating_profit_margin_pct"] >= float(filters["min_opm"]))]
    if filters.get("max_de") is not None:
        # Carve out Financials from strict D/E penalty unless explicitly searching debt-free
        max_de = float(filters["max_de"])
        if max_de == 0.0:
            out = out[out["debt_to_equity"].notna() & (out["debt_to_equity"] <= 0.0)]
        else:
            out = out[
                (out["broad_sector"] == "Financials")
                | (out["debt_to_equity"].notna() & (out["debt_to_equity"] <= max_de))
            ]
    if filters.get("min_icr") is not None:
        out = out[
            (out["interest_coverage_label"] == "Debt Free")
            | (out["interest_coverage"].notna() & (out["interest_coverage"] >= float(filters["min_icr"])))
        ]
    if filters.get("min_fcf") is not None:
        out = out[out["free_cash_flow_cr"].notna() & (out["free_cash_flow_cr"] >= float(filters["min_fcf"]))]
    if filters.get("min_fcf_yield") is not None:
        out = out[out["fcf_yield_pct"].notna() & (out["fcf_yield_pct"] >= float(filters["min_fcf_yield"]))]
    if filters.get("min_rev_cagr_3yr") is not None:
        out = out[out["revenue_cagr_3yr"].notna() & (out["revenue_cagr_3yr"] >= float(filters["min_rev_cagr_3yr"]))]
    if filters.get("min_rev_cagr_5yr") is not None:
        out = out[out["revenue_cagr_5yr"].notna() & (out["revenue_cagr_5yr"] >= float(filters["min_rev_cagr_5yr"]))]
    if filters.get("min_pat_cagr_5yr") is not None:
        out = out[out["pat_cagr_5yr"].notna() & (out["pat_cagr_5yr"] >= float(filters["min_pat_cagr_5yr"]))]
    if filters.get("max_pe") is not None:
        out = out[out["pe_ratio"].notna() & (out["pe_ratio"] <= float(filters["max_pe"]))]
    if filters.get("max_pb") is not None:
        out = out[out["pb_ratio"].notna() & (out["pb_ratio"] <= float(filters["max_pb"]))]
    if filters.get("max_ev_ebitda") is not None:
        out = out[out["ev_ebitda"].notna() & (out["ev_ebitda"] <= float(filters["max_ev_ebitda"]))]
    if filters.get("min_div_yield") is not None:
        out = out[out["dividend_yield_pct"].notna() & (out["dividend_yield_pct"] >= float(filters["min_div_yield"]))]
    if filters.get("max_div_payout") is not None:
        out = out[out["dividend_payout_ratio_pct"].notna() & (out["dividend_payout_ratio_pct"] <= float(filters["max_div_payout"]))]
    if filters.get("min_sales") is not None:
        out = out[out["sales"].notna() & (out["sales"] >= float(filters["min_sales"]))]
    if filters.get("min_health_score") is not None:
        out = out[out["composite_score"].notna() & (out["composite_score"] >= float(filters["min_health_score"]))]
    return out


def export_screener_workbook(
    db_path: str = "data/nifty100.db",
    output_path: str = "output/screener_output.xlsx",
) -> Dict[str, pd.DataFrame]:
    """Run all 6 preset screeners + full universe sheet and export styled Excel workbook."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    universe = load_latest_universe(db_path)
    results: Dict[str, pd.DataFrame] = {"Full_Universe_92": universe.sort_values("composite_score", ascending=False)}

    for preset_name, cfg in PRESET_DEFINITIONS.items():
        filtered = apply_screener_filters(universe, cfg["filters"])
        rank_col = cfg["rank_by"]
        if rank_col in filtered.columns:
            filtered = filtered.sort_values(rank_col, ascending=cfg["ascending"], na_position="last")
        results[preset_name[:30]] = filtered.reset_index(drop=True)

    header_fill = PatternFill("solid", fgColor="1B365D")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    zebra_fill = PatternFill("solid", fgColor="F4F7FA")
    thin_border = Border(
        left=Side(style="thin", color="D9E1E8"),
        right=Side(style="thin", color="D9E1E8"),
        top=Side(style="thin", color="D9E1E8"),
        bottom=Side(style="thin", color="D9E1E8"),
    )

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name, df in results.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            ws = writer.sheets[sheet_name]
            ws.freeze_panes = "C2"
            ws.auto_filter.ref = ws.dimensions
            for col_idx in range(1, ws.max_column + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                col_letter = get_column_letter(col_idx)
                max_len = max(
                    len(str(ws.cell(row=r, column=col_idx).value or ""))
                    for r in range(1, min(ws.max_row + 1, 50))
                )
                ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 34)
            for row_idx in range(2, ws.max_row + 1):
                fill = zebra_fill if row_idx % 2 == 0 else PatternFill(fill_type=None)
                for col_idx in range(1, ws.max_column + 1):
                    c = ws.cell(row=row_idx, column=col_idx)
                    if fill.fill_type:
                        c.fill = fill
                    c.border = thin_border

    return results


if __name__ == "__main__":
    export_screener_workbook()
