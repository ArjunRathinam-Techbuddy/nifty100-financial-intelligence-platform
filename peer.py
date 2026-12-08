"""Peer Comparison Engine (Module 4): within-group percentile ranks, radar PNGs, and Excel export."""

from __future__ import annotations

import os
import sqlite3
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl.styles import Font, PatternFill

from src.analytics.screener.engine import load_latest_universe

PEER_METRICS = [
    "return_on_equity_pct",
    "return_on_capital_employed_pct",
    "net_profit_margin_pct",
    "operating_profit_margin_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "eps_cagr_5yr",
    "asset_turnover",
    "cfo_to_pat_ratio",
    "fcf_conversion_pct",
    "fcf_yield_pct",
    "pe_ratio",
    "pb_ratio",
    "ev_ebitda",
    "dividend_yield_pct",
    "composite_score",
]

RADAR_AXES = [
    ("return_on_equity_pct", "ROE %", False),
    ("return_on_capital_employed_pct", "ROCE %", False),
    ("net_profit_margin_pct", "NPM %", False),
    ("debt_to_equity", "Low D/E", True),
    ("free_cash_flow_cr", "FCF Cr", False),
    ("pat_cagr_5yr", "PAT 5Y CAGR", False),
    ("revenue_cagr_5yr", "Rev 5Y CAGR", False),
    ("eps_cagr_5yr", "EPS 5Y CAGR", False),
]


def build_peer_intelligence(
    db_path: str = "data/nifty100.db",
    output_xlsx: str = "output/peer_comparison.xlsx",
    radar_dir: str = "reports/radar_charts",
) -> pd.DataFrame:
    """Compute peer percentiles for 11 groups, save peer_comparison.xlsx, and render 92 radar PNGs."""
    os.makedirs(os.path.dirname(output_xlsx), exist_ok=True)
    os.makedirs(radar_dir, exist_ok=True)

    universe = load_latest_universe(db_path)
    with sqlite3.connect(db_path) as conn:
        pg = pd.read_sql("SELECT peer_group_name, company_id, is_benchmark FROM peer_groups", conn)

    merged = pd.merge(pg, universe, on="company_id", how="inner")
    pct_records: List[Dict[str, object]] = []

    for gname, grp in merged.groupby("peer_group_name"):
        for m in PEER_METRICS:
            if m not in grp.columns:
                continue
            asc = m in {"debt_to_equity", "pe_ratio", "pb_ratio", "ev_ebitda"}
            ranks = grp[m].rank(pct=True, ascending=not asc) * 100.0
            for idx, row in grp.iterrows():
                pct_records.append(
                    {
                        "company_id": row["company_id"],
                        "peer_group": gname,
                        "metric": m,
                        "value": round(float(row[m]), 2) if pd.notna(row[m]) else None,
                        "percentile_rank": round(float(ranks.loc[idx]), 1) if pd.notna(ranks.loc[idx]) else None,
                        "year": row["fy_year"],
                    }
                )

    pct_df = pd.DataFrame(pct_records)
    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM peer_percentiles;")
        pct_df.to_sql("peer_percentiles", conn, if_exists="append", index=False)

    # Export peer_comparison.xlsx (one sheet per peer group)
    hdr_fill = PatternFill("solid", fgColor="1B365D")
    hdr_font = Font(bold=True, color="FFFFFF")
    green_fill = PatternFill("solid", fgColor="D4EDDA")
    red_fill = PatternFill("solid", fgColor="F8D7DA")

    with pd.ExcelWriter(output_xlsx, engine="openpyxl") as writer:
        for gname, grp in merged.groupby("peer_group_name"):
            cols = ["company_id", "company_name", "is_benchmark", "health_band"] + [
                c for c in PEER_METRICS if c in grp.columns
            ]
            sub = grp[cols].sort_values("composite_score", ascending=False).reset_index(drop=True)
            sname = gname[:30]
            sub.to_excel(writer, sheet_name=sname, index=False)
            ws = writer.sheets[sname]
            for c_i in range(1, ws.max_column + 1):
                cell = ws.cell(row=1, column=c_i)
                cell.fill = hdr_fill
                cell.font = hdr_font
            # Highlight top/bottom quartile cells on composite_score
            comp_col_idx = cols.index("composite_score") + 1
            for r_i in range(2, ws.max_row + 1):
                val = ws.cell(row=r_i, column=comp_col_idx).value
                if isinstance(val, (int, float)):
                    if val >= 70:
                        ws.cell(row=r_i, column=comp_col_idx).fill = green_fill
                    elif val < 45:
                        ws.cell(row=r_i, column=comp_col_idx).fill = red_fill

    # Generate 92 radar chart PNGs (one per company vs peer group or sector average)
    angles = np.linspace(0, 2 * np.pi, len(RADAR_AXES), endpoint=False).tolist()
    angles += angles[:1]
    labels = [ax[1] for ax in RADAR_AXES]

    # Precompute percentiles across universe as fallback for companies outside 11 named peer groups
    uni_scaled: Dict[str, pd.Series] = {}
    for col, _, invert in RADAR_AXES:
        r = universe[col].rank(pct=True, ascending=not invert) * 100.0
        uni_scaled[col] = r.fillna(50.0)
    uni_radar_df = pd.DataFrame(uni_scaled)
    uni_radar_df["company_id"] = universe["company_id"]
    uni_radar_df["broad_sector"] = universe["broad_sector"]
    uni_radar_df = uni_radar_df.set_index("company_id")

    pg_lookup = pg.groupby("company_id")["peer_group_name"].first().to_dict()

    for _, row in universe.iterrows():
        cid = row["company_id"]
        sec = row["broad_sector"]
        gname = pg_lookup.get(cid)
        comp_vals = [float(uni_radar_df.loc[cid, ax[0]]) for ax in RADAR_AXES]
        if gname:
            peers = merged[merged["peer_group_name"] == gname]["company_id"].tolist()
            avg_vals = [float(uni_radar_df.loc[uni_radar_df.index.isin(peers), ax[0]].mean()) for ax in RADAR_AXES]
            ref_label = f"{gname} Avg"
        else:
            avg_vals = [float(uni_radar_df[uni_radar_df["broad_sector"] == sec][ax[0]].mean()) for ax in RADAR_AXES]
            ref_label = f"{sec} Avg"

        c_plot = comp_vals + comp_vals[:1]
        a_plot = avg_vals + avg_vals[:1]

        fig, ax = plt.subplots(figsize=(5.2, 4.6), subplot_kw=dict(polar=True))
        ax.plot(angles, c_plot, linewidth=2.0, color="#1B365D", label=cid)
        ax.fill(angles, c_plot, color="#1B365D", alpha=0.22)
        ax.plot(angles, a_plot, linewidth=1.6, linestyle="--", color="#E07A5F", label=ref_label)
        ax.fill(angles, a_plot, color="#E07A5F", alpha=0.10)
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(labels, fontsize=8)
        ax.set_ylim(0, 100)
        ax.set_yticks([25, 50, 75, 100])
        ax.set_yticklabels(["25", "50", "75", "100"], fontsize=7, color="grey")
        ax.set_title(f"{cid} vs {ref_label} (Percentile)", size=10, fontweight="bold", pad=14)
        ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.12), fontsize=8)
        plt.tight_layout()
        fig.savefig(os.path.join(radar_dir, f"{cid}_radar.png"), dpi=130)
        plt.close(fig)

    return pct_df


if __name__ == "__main__":
    build_peer_intelligence()
