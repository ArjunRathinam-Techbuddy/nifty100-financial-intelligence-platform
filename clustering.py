"""Statistical Analysis, Portfolio Stats & KMeans Clustering (Module 10 -> D-19)."""

from __future__ import annotations

import os
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from src.analytics.screener.engine import load_latest_universe

CLUSTER_NAMES = {
    0: "High-Quality Compounders",
    1: "Steady Cash Generators",
    2: "High-Growth Challengers",
    3: "Capital-Intensive Cyclicals",
    4: "Leveraged / Financials",
}


def run_statistical_clustering(
    db_path: str = "data/nifty100.db",
    output_dir: str = "output",
) -> pd.DataFrame:
    """Run 5-cluster KMeans profiling, portfolio P10-P90 stats, and Z-score outlier report."""
    os.makedirs(output_dir, exist_ok=True)
    uni = load_latest_universe(db_path)

    features = [
        "return_on_equity_pct",
        "debt_to_equity",
        "revenue_cagr_5yr",
        "fcf_conversion_pct",
        "pe_ratio",
    ]
    X_raw = uni[features].copy()
    for col in features:
        X_raw[col] = X_raw[col].fillna(X_raw[col].median())

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_raw)
    km = KMeans(n_clusters=5, random_state=42, n_init=10)
    labels = km.fit_predict(X_scaled)
    dists = np.linalg.norm(X_scaled - km.cluster_centers_[labels], axis=1)

    # Order cluster IDs deterministically by mean ROE descending
    temp = pd.DataFrame({"raw_cluster": labels, "roe": X_raw["return_on_equity_pct"]})
    order = temp.groupby("raw_cluster")["roe"].mean().sort_values(ascending=False).index.tolist()
    remap = {old_id: new_id for new_id, old_id in enumerate(order)}
    mapped_labels = [remap[int(x)] for x in labels]

    cluster_df = pd.DataFrame({
        "company_id": uni["company_id"],
        "company_name": uni["company_name"],
        "broad_sector": uni["broad_sector"],
        "cluster_id": mapped_labels,
        "cluster_name": [CLUSTER_NAMES[i] for i in mapped_labels],
        "distance_from_centroid": np.round(dists, 4),
    })
    cluster_df.to_csv(os.path.join(output_dir, "cluster_labels.csv"), index=False)

    # Portfolio P10..P90 stats
    stat_metrics = [
        "return_on_equity_pct", "return_on_capital_employed_pct", "net_profit_margin_pct",
        "operating_profit_margin_pct", "debt_to_equity", "free_cash_flow_cr",
        "revenue_cagr_5yr", "pat_cagr_5yr", "pe_ratio", "composite_score"
    ]
    stat_rows = []
    for m in stat_metrics:
        s = uni[m].dropna()
        stat_rows.append({
            "metric": m,
            "count": int(len(s)),
            "P10": round(float(np.percentile(s, 10)), 2),
            "P25": round(float(np.percentile(s, 25)), 2),
            "P50": round(float(np.percentile(s, 50)), 2),
            "P75": round(float(np.percentile(s, 75)), 2),
            "P90": round(float(np.percentile(s, 90)), 2),
            "Mean": round(float(s.mean()), 2),
            "Std": round(float(s.std()), 2),
        })
    pd.DataFrame(stat_rows).to_csv(os.path.join(output_dir, "portfolio_stats.csv"), index=False)

    # Sector Z-score outlier report (|Z| > 2.5)
    outliers = []
    for sec, grp in uni.groupby("broad_sector"):
        for m in stat_metrics:
            s = grp[m].dropna()
            if len(s) < 3 or s.std() == 0:
                continue
            z = (grp[m] - s.mean()) / s.std()
            for idx, zval in z.items():
                if pd.notna(zval) and abs(zval) > 2.5:
                    outliers.append({
                        "company_id": uni.at[idx, "company_id"],
                        "metric": m,
                        "value": round(float(uni.at[idx, m]), 2),
                        "z_score": round(float(zval), 2),
                        "sector": sec,
                        "sector_mean": round(float(s.mean()), 2),
                        "sector_std": round(float(s.std()), 2),
                    })
    pd.DataFrame(
        outliers,
        columns=["company_id", "metric", "value", "z_score", "sector", "sector_mean", "sector_std"],
    ).to_csv(os.path.join(output_dir, "outlier_report.csv"), index=False)

    return cluster_df
