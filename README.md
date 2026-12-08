# Nifty 100 Financial Intelligence Platform (v1.0)

Production-grade fundamental analytics platform covering **92 Nifty 100 companies**, **12 datasets**, **30+ computed financial KPIs**, a **0–100 Composite Health Score**, **18-filter Investment Screener**, **11-group Peer Comparison Engine**, **8-screen Streamlit Dashboard**, **16-endpoint FastAPI REST Server**, and **automated ReportLab PDF/Excel reporting**.

## Quick Start (< 10 Minutes)

```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run full end-to-end data, analytics & PDF reporting pipeline
python3 run_pipeline.py

# 4. Run automated pytest test suite (60+ test cases)
pytest tests/ -v --html=reports/pytest_report.html --self-contained-html

# 5. Launch interactive Streamlit dashboard (http://localhost:8501)
streamlit run src/dashboard/app.py

# 6. Launch FastAPI server & OpenAPI docs (http://localhost:8000/docs)
uvicorn src.api.main:app --port 8000
```

## Directory Structure

- `data/raw/` — 7 core read-only Excel datasets (`companies`, `profitandloss`, `balancesheet`, `cashflow`, `analysis`, `documents`, `prosandcons`)
- `data/supporting/` — 5 supplementary Excel datasets (`sectors`, `stock_prices`, `market_cap`, `financial_ratios`, `peer_groups`)
- `data/nifty100.db` — Normalized SQLite database (12 tables with FK constraints)
- `src/etl/` — Ingestion, ticker/year normalization, DQ-01..DQ-16 validator, SQLite schema
- `src/analytics/` — Ratio engine, CAGR calculator, cash-flow classifier, screener, peer comparison, valuation, KMeans clustering
- `src/nlp/` — `analysis.xlsx` regex parser and rule-based Pros & Cons generator
- `src/dashboard/` — 8-screen interactive Streamlit web application
- `src/api/` — 16-endpoint FastAPI REST service
- `src/reports/` — ReportLab PDF generator (92 tearsheets, 11 sector reports, portfolio summary, analyst guide, checklist)
- `tests/` — Unit and integration test suite (`etl/`, `kpi/`, `dq/`, `api/`)
- `output/` — Generated CSV/Excel/SQL deliverables (`load_audit.csv`, `validation_failures.csv`, `screener_output.xlsx`, `peer_comparison.xlsx`, `valuation_summary.xlsx`, `cashflow_intelligence.xlsx`, `cluster_labels.csv`, etc.)
