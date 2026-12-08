"""Nifty 100 Financial Intelligence Platform — Interactive Streamlit Dashboard (Module 5)."""

from __future__ import annotations

import os
import sys
import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from src.analytics.screener.engine import PRESET_DEFINITIONS, apply_screener_filters, load_latest_universe
from src.dashboard.utils.charts import plot_cashflow_bars, plot_revenue_pat_trend, plot_sector_bubble
from src.dashboard.utils.db import DB_PATH, run_query

st.set_page_config(
    page_title="N100 Financial Intelligence Platform",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.sidebar.title("📊 N100 Intelligence")
st.sidebar.caption("92 Companies · 30+ KPIs · v1.0")
page = st.sidebar.radio(
    "Navigation",
    [
        "1. Home / Overview",
        "2. Company Profile",
        "3. Investment Screener",
        "4. Peer Comparison",
        "5. Trend & Growth",
        "6. Sector & Valuation",
        "7. Capital Allocation",
        "8. Annual Reports",
    ],
)
st.sidebar.info("Note: Stock price & market cap multiples use SIMULATED datasets per project specification.")

universe = load_latest_universe(DB_PATH)

if page == "1. Home / Overview":
    st.title("Nifty 100 Financial Intelligence Platform")
    st.markdown("Production-grade fundamental analytics, health scoring (0–100), and sector intelligence across **92 Nifty 100 constituents**.")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Universe Coverage", f"{len(universe)} Cos")
    c2.metric("Median ROE", f"{universe['return_on_equity_pct'].median():.1f}%")
    c3.metric("Median P/E (Sim)", f"{universe['pe_ratio'].median():.1f}x")
    c4.metric("Avg Health Score", f"{universe['composite_score'].mean():.1f} / 100")
    c5.metric("Debt-Free Cos", f"{int((universe['debt_to_equity'] == 0).sum())}")

    col_a, col_b = st.columns(2)
    with col_a:
        band_counts = universe["health_band"].value_counts().reset_index()
        band_counts.columns = ["Health Band", "Companies"]
        fig_b = px.bar(band_counts, x="Health Band", y="Companies", color="Health Band", title="Financial Health Score Distribution")
        st.plotly_chart(fig_b, use_container_width=True)
    with col_b:
        sec_counts = universe["broad_sector"].value_counts().reset_index()
        sec_counts.columns = ["Sector", "Companies"]
        fig_s = px.pie(sec_counts, names="Sector", values="Companies", title="Universe Breakdown by Broad Sector")
        st.plotly_chart(fig_s, use_container_width=True)

    st.subheader("Top 15 Companies by Composite Financial Health Score")
    top_cols = ["company_id", "company_name", "broad_sector", "composite_score", "health_band", "return_on_equity_pct", "debt_to_equity", "free_cash_flow_cr", "pe_ratio"]
    st.dataframe(universe.sort_values("composite_score", ascending=False)[top_cols].head(15), use_container_width=True)

elif page == "2. Company Profile":
    st.title("Company Intelligence Profile")
    tickers = sorted(universe["company_id"].tolist())
    sel_ticker = st.selectbox("Select NSE Ticker", tickers, index=tickers.index("TCS") if "TCS" in tickers else 0)
    comp = run_query("SELECT * FROM companies WHERE id = ?", (sel_ticker,)).iloc[0]
    u_row = universe[universe["company_id"] == sel_ticker].iloc[0]

    st.subheader(f"{comp['company_name']} ({sel_ticker}) — {u_row['broad_sector']} / {u_row['sub_sector']}")
    st.write(comp["about_company"] or "No description available.")
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Health Score", f"{u_row['composite_score']:.1f} ({u_row['health_band']})")
    m2.metric("ROE", f"{u_row['return_on_equity_pct']:.1f}%" if pd.notna(u_row['return_on_equity_pct']) else "N/A")
    m3.metric("ROCE", f"{u_row['return_on_capital_employed_pct']:.1f}%" if pd.notna(u_row['return_on_capital_employed_pct']) else "N/A")
    m4.metric("Debt / Equity", f"{u_row['debt_to_equity']:.2f}x" if pd.notna(u_row['debt_to_equity']) else "N/A")
    m5.metric("Free Cash Flow", f"₹{u_row['free_cash_flow_cr']:,.0f} Cr" if pd.notna(u_row['free_cash_flow_cr']) else "N/A")
    m6.metric("P/E Ratio", f"{u_row['pe_ratio']:.1f}x" if pd.notna(u_row['pe_ratio']) else "N/A")

    pl_df = run_query("SELECT * FROM profitandloss WHERE company_id = ? ORDER BY year", (sel_ticker,))
    cf_df = run_query("SELECT * FROM cashflow WHERE company_id = ? ORDER BY year", (sel_ticker,))
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(plot_revenue_pat_trend(pl_df, sel_ticker), use_container_width=True)
    with c2:
        st.plotly_chart(plot_cashflow_bars(cf_df, sel_ticker), use_container_width=True)

    ratios_df = run_query("SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year DESC", (sel_ticker,))
    st.subheader("Historical Computed Financial KPIs")
    st.dataframe(ratios_df, use_container_width=True)

elif page == "3. Investment Screener":
    st.title("Multi-Parameter Investment Screener (18 Filters & 6 Presets)")
    preset_choice = st.selectbox("Select Pre-Built Strategy Template", ["Custom Filter"] + list(PRESET_DEFINITIONS.keys()))

    if preset_choice != "Custom Filter":
        cfg = PRESET_DEFINITIONS[preset_choice]
        filtered = apply_screener_filters(universe, cfg["filters"]).sort_values(cfg["rank_by"], ascending=cfg["ascending"])
    else:
        col1, col2, col3, col4 = st.columns(4)
        min_roe = col1.slider("Min ROE (%)", 0.0, 50.0, 12.0)
        max_de = col2.slider("Max Debt/Equity", 0.0, 5.0, 1.5)
        min_fcf = col3.number_input("Min Free Cash Flow (Cr)", value=0.0)
        max_pe = col4.slider("Max P/E Ratio", 5.0, 100.0, 50.0)
        sec_opt = st.selectbox("Broad Sector", ["All"] + sorted(universe["broad_sector"].dropna().unique().tolist()))
        flt = {"min_roe": min_roe, "max_de": max_de, "min_fcf": min_fcf, "max_pe": max_pe}
        if sec_opt != "All":
            flt["sector"] = sec_opt
        filtered = apply_screener_filters(universe, flt).sort_values("composite_score", ascending=False)

    st.success(f"Matched {len(filtered)} companies")
    st.dataframe(filtered, use_container_width=True)
    st.download_button("Download Screener Results (CSV)", filtered.to_csv(index=False), "screener_results.csv", "text/csv")

elif page == "4. Peer Comparison":
    st.title("Peer Group Intelligence & Percentile Benchmarking")
    groups = run_query("SELECT DISTINCT peer_group_name FROM peer_groups ORDER BY peer_group_name")["peer_group_name"].tolist()
    sel_grp = st.selectbox("Select Peer Group", groups)
    members = run_query("SELECT company_id, is_benchmark FROM peer_groups WHERE peer_group_name = ?", (sel_grp,))
    peer_df = universe.merge(members, on="company_id").sort_values("composite_score", ascending=False)
    st.dataframe(peer_df[["company_id", "company_name", "is_benchmark", "composite_score", "return_on_equity_pct", "return_on_capital_employed_pct", "debt_to_equity", "free_cash_flow_cr", "pe_ratio"]], use_container_width=True)

    radar_path = os.path.join("reports/radar_charts", f"{peer_df.iloc[0]['company_id']}_radar.png")
    if os.path.exists(radar_path):
        st.image(radar_path, caption=f"Top-Ranked Peer Radar Chart: {peer_df.iloc[0]['company_id']}")

elif page == "5. Trend & Growth":
    st.title("Multi-Year Trend & CAGR Analysis")
    sel_t = st.selectbox("Select Company", sorted(universe["company_id"].tolist()))
    hist = run_query("SELECT year, return_on_equity_pct, return_on_capital_employed_pct, net_profit_margin_pct, operating_profit_margin_pct, composite_score FROM financial_ratios WHERE company_id = ? ORDER BY year", (sel_t,))
    fig = px.line(hist, x="year", y=["return_on_equity_pct", "return_on_capital_employed_pct", "net_profit_margin_pct", "operating_profit_margin_pct"], markers=True, title=f"{sel_t} — Profitability & Return Ratios Over Time")
    st.plotly_chart(fig, use_container_width=True)

elif page == "6. Sector & Valuation":
    st.title("Sector Benchmarking & Valuation Multiples")
    st.plotly_chart(plot_sector_bubble(universe), use_container_width=True)
    sec_summary = universe.groupby("broad_sector").agg(
        companies=("company_id", "count"),
        median_roe=("return_on_equity_pct", "median"),
        median_opm=("operating_profit_margin_pct", "median"),
        median_de=("debt_to_equity", "median"),
        median_pe=("pe_ratio", "median"),
        avg_health_score=("composite_score", "mean"),
    ).round(2).reset_index()
    st.dataframe(sec_summary, use_container_width=True)

elif page == "7. Capital Allocation":
    st.title("Capital Allocation Regime Map (CFO / CFI / CFF)")
    cap_counts = universe["capital_allocation_label"].value_counts().reset_index()
    cap_counts.columns = ["Regime", "Companies"]
    fig = px.treemap(cap_counts, path=["Regime"], values="Companies", title="Nifty 100 Capital Allocation Regimes")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(universe[["company_id", "company_name", "broad_sector", "capital_allocation_label", "free_cash_flow_cr", "cfo_to_pat_ratio", "capex_intensity_pct"]], use_container_width=True)

elif page == "8. Annual Reports":
    st.title("BSE Annual Report Document Repository (1,457+ Verified Links)")
    sel_c = st.selectbox("Filter by Company", ["ALL"] + sorted(universe["company_id"].tolist()))
    if sel_c == "ALL":
        docs = run_query("SELECT company_id, Year, Annual_Report, is_url_valid FROM documents ORDER BY Year DESC, company_id LIMIT 200")
    else:
        docs = run_query("SELECT company_id, Year, Annual_Report, is_url_valid FROM documents WHERE company_id = ? ORDER BY Year DESC", (sel_c,))
    st.dataframe(docs, use_container_width=True)
