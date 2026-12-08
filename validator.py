"""Data Quality (DQ) rule validation engine implementing DQ-01 through DQ-16."""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Tuple

import pandas as pd

logger = logging.getLogger(__name__)


def validate_datasets(
    tables: Dict[str, pd.DataFrame],
) -> Tuple[Dict[str, pd.DataFrame], pd.DataFrame]:
    """Validate all ingested tables against DQ-01..DQ-16 and return cleaned tables + failure log."""
    failures: List[Dict[str, object]] = []

    def log_dq(
        rule_id: str,
        table: str,
        company_id: object,
        year: object,
        field: str,
        issue: str,
        severity: str,
    ) -> None:
        failures.append(
            {
                "rule_id": rule_id,
                "table_name": table,
                "company_id": company_id if company_id is not None else "MISSING",
                "year": year if year is not None else "N/A",
                "field": field,
                "issue": issue,
                "severity": severity,
            }
        )

    # DQ-01: Company PK Uniqueness
    comp_df = tables["companies"].copy()
    if len(comp_df) != comp_df["id"].nunique():
        dups = comp_df[comp_df.duplicated("id", keep=False)]["id"].tolist()
        log_dq("DQ-01", "companies", str(dups), "N/A", "id", "Duplicate company primary key", "CRITICAL")
        raise ValueError(f"DQ-01 CRITICAL: Duplicate company IDs detected: {dups}")

    valid_tickers = set(comp_df["id"].dropna().unique())
    sector_map = (
        tables["sectors"].set_index("company_id")["broad_sector"].to_dict()
        if "sectors" in tables
        else {}
    )

    # DQ-08: Ticker Format check across all tables
    for tname, df in tables.items():
        id_col = "id" if tname == "companies" else "company_id"
        if id_col not in df.columns:
            continue
        bad_mask = df[id_col].isna() | (~df[id_col].astype(str).str.len().between(2, 15))
        for idx, row in df[bad_mask].iterrows():
            log_dq("DQ-08", tname, row.get(id_col), row.get("year", "N/A"), id_col, "Invalid ticker format/length", "CRITICAL")
        tables[tname] = df[~bad_mask].copy()

    # DQ-03: FK Integrity across child tables
    for tname, df in tables.items():
        if tname == "companies" or "company_id" not in df.columns:
            continue
        orphan_mask = ~df["company_id"].isin(valid_tickers)
        for _, row in df[orphan_mask].iterrows():
            log_dq("DQ-03", tname, row["company_id"], row.get("year", "N/A"), "company_id", "Orphan FK ticker not in companies", "CRITICAL")
        tables[tname] = df[~orphan_mask].copy()

    # DQ-07: Year Format validation for time-series tables
    for tname in ["profitandloss", "balancesheet", "cashflow"]:
        df = tables[tname]
        bad_yr = ~df["year"].astype(str).str.match(r"^(19|20)\d{2}-(0[1-9]|1[0-2])$")
        for _, row in df[bad_yr].iterrows():
            log_dq("DQ-07", tname, row["company_id"], row["year"], "year", f"Unparseable year: {row['year']}", "CRITICAL")
        tables[tname] = df[~bad_yr].copy()

    # DQ-02: Annual PK Uniqueness (company_id, year)
    for tname in ["profitandloss", "balancesheet", "cashflow"]:
        df = tables[tname]
        dups = df[df.duplicated(subset=["company_id", "year"], keep="last")]
        for _, row in dups.iterrows():
            log_dq("DQ-02", tname, row["company_id"], row["year"], "company_id,year", "Duplicate (company_id, year) deduplicated keeping last", "WARNING")
        tables[tname] = df.drop_duplicates(subset=["company_id", "year"], keep="last").copy()

    # DQ-04 & DQ-15: Balance Sheet Balance
    bs = tables["balancesheet"]
    for _, row in bs.iterrows():
        ta = row.get("total_assets")
        tl = row.get("total_liabilities")
        if pd.notna(ta) and pd.notna(tl) and ta != 0:
            diff_pct = abs(ta - tl) / abs(ta)
            if diff_pct > 0.01:
                log_dq("DQ-04", "balancesheet", row["company_id"], row["year"], "total_assets", f"Assets ({ta}) != Liabilities ({tl}) by {diff_pct*100:.2f}%", "WARNING")
            elif ta != tl:
                log_dq("DQ-15", "balancesheet", row["company_id"], row["year"], "total_assets", f"Minor rounding diff: Assets={ta}, Liabilities={tl}", "INFO")

    # DQ-10: Non-Negative Fixed Assets
    neg_fa = bs["fixed_assets"].notna() & (bs["fixed_assets"] < 0)
    for _, row in bs[neg_fa].iterrows():
        log_dq("DQ-10", "balancesheet", row["company_id"], row["year"], "fixed_assets", f"Negative fixed_assets ({row['fixed_assets']}) coerced to 0", "WARNING")
    bs.loc[neg_fa, "fixed_assets"] = 0.0
    tables["balancesheet"] = bs

    # DQ-05, DQ-06, DQ-11, DQ-12, DQ-14 on Profit & Loss
    pl = tables["profitandloss"]
    for _, row in pl.iterrows():
        cid = row["company_id"]
        yr = row["year"]
        sales = row.get("sales")
        op = row.get("operating_profit")
        opm = row.get("opm_percentage")
        tax = row.get("tax_percentage")
        div_p = row.get("dividend_payout")
        np_val = row.get("net_profit")
        eps = row.get("eps")

        # DQ-06: Positive Sales (non-bank)
        if pd.isna(sales) or sales <= 0:
            if sector_map.get(cid) != "Financials":
                log_dq("DQ-06", "profitandloss", cid, yr, "sales", f"Non-positive sales ({sales})", "WARNING")
        elif pd.notna(op) and pd.notna(opm):
            calc_opm = (op / sales) * 100.0
            if abs(opm - calc_opm) > 1.0:
                log_dq("DQ-05", "profitandloss", cid, yr, "opm_percentage", f"Source OPM {opm:.2f}% vs computed {calc_opm:.2f}%", "WARNING")

        # DQ-11: Tax Rate Range
        if pd.notna(tax) and (tax < 0 or tax > 60):
            log_dq("DQ-11", "profitandloss", cid, yr, "tax_percentage", f"Tax rate {tax}% outside [0, 60]%", "WARNING")

        # DQ-12: Dividend Payout Cap
        if pd.notna(div_p) and div_p > 200:
            log_dq("DQ-12", "profitandloss", cid, yr, "dividend_payout", f"Dividend payout {div_p}% > 200%", "WARNING")

        # DQ-14: EPS Sign Consistency
        if pd.notna(np_val) and np_val > 0 and pd.notna(eps) and eps <= 0:
            log_dq("DQ-14", "profitandloss", cid, yr, "eps", f"Positive net_profit ({np_val}) with non-positive EPS ({eps})", "WARNING")

    # DQ-09: Net Cash Check
    cf = tables["cashflow"]
    for idx, row in cf.iterrows():
        cfo = row.get("operating_activity")
        cfi = row.get("investing_activity")
        cff = row.get("financing_activity")
        ncf = row.get("net_cash_flow")
        if pd.notna(cfo) and pd.notna(cfi) and pd.notna(cff):
            comp_ncf = cfo + cfi + cff
            if pd.isna(ncf) or abs(ncf - comp_ncf) > 10.0:
                log_dq("DQ-09", "cashflow", row["company_id"], row["year"], "net_cash_flow", f"Net CF ({ncf}) != CFO+CFI+CFF ({comp_ncf:.2f}); recomputed", "WARNING")
                cf.at[idx, "net_cash_flow"] = round(comp_ncf, 2)
    tables["cashflow"] = cf

    # DQ-13: Document URL pattern check (offline-safe format validation)
    docs = tables["documents"].copy()
    url_valid_flags = []
    for _, row in docs.iterrows():
        url = str(row.get("Annual_Report") or "").strip()
        is_ok = bool(re.match(r"^https?://[^\s]+\.pdf(\?.*)?$", url, flags=re.IGNORECASE))
        url_valid_flags.append(1 if is_ok else 0)
        if not is_ok:
            log_dq("DQ-13", "documents", row["company_id"], row.get("Year"), "Annual_Report", f"Invalid or non-PDF URL format: {url[:80]}", "WARNING")
    docs["is_url_valid"] = url_valid_flags
    tables["documents"] = docs

    # DQ-16: Coverage Check (>= 5 years per company)
    for tname in ["profitandloss", "balancesheet", "cashflow"]:
        counts = tables[tname].groupby("company_id")["year"].nunique()
        for cid in valid_tickers:
            yrs = int(counts.get(cid, 0))
            if yrs < 5:
                log_dq("DQ-16", tname, cid, "ALL", "year", f"Only {yrs} years of history (< 5 required)", "WARNING")

    failures_df = pd.DataFrame(
        failures,
        columns=["rule_id", "table_name", "company_id", "year", "field", "issue", "severity"],
    )
    return tables, failures_df
