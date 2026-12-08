"""Reusable Plotly visualisations for the Nifty 100 Streamlit dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def plot_revenue_pat_trend(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Render dual-bar Sales & Net Profit historical chart."""
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df["year"], y=df["sales"], name="Sales (Cr)", marker_color="#1B365D"))
    fig.add_trace(go.Bar(x=df["year"], y=df["net_profit"], name="Net Profit (Cr)", marker_color="#2A9D8F"))
    fig.update_layout(
        title=f"{ticker} — Historical Sales & Net Profit (₹ Cr)",
        barmode="group",
        template="plotly_white",
        height=380,
    )
    return fig


def plot_cashflow_bars(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Render CFO, CFI, CFF, and Free Cash Flow grouped bar chart."""
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df["year"], y=df["operating_activity"], name="CFO", marker_color="#2A9D8F"))
    fig.add_trace(go.Bar(x=df["year"], y=df["investing_activity"], name="CFI", marker_color="#E76F51"))
    fig.add_trace(go.Bar(x=df["year"], y=df["financing_activity"], name="CFF", marker_color="#457B9D"))
    fig.update_layout(
        title=f"{ticker} — Cash Flow Breakdown (₹ Cr)",
        barmode="group",
        template="plotly_white",
        height=380,
    )
    return fig


def plot_sector_bubble(df: pd.DataFrame) -> go.Figure:
    """Render Sector Revenue vs ROE bubble chart sized by Market Cap."""
    clean = df.dropna(subset=["sales", "return_on_equity_pct"]).copy()
    clean["mkt_size"] = clean["market_cap_crore"].fillna(20000).clip(lower=5000)
    fig = px.scatter(
        clean,
        x="sales",
        y="return_on_equity_pct",
        size="mkt_size",
        color="broad_sector",
        hover_name="company_id",
        hover_data=["company_name", "composite_score", "pe_ratio"],
        title="Nifty 100 Universe: Revenue (₹ Cr) vs ROE (%) by Sector",
        labels={"sales": "Sales (₹ Cr)", "return_on_equity_pct": "ROE (%)"},
        template="plotly_white",
        height=460,
    )
    return fig
