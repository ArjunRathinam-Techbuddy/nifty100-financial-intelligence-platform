"""End-to-end build script: runs ETL, Ratio Engine, Screener, Peers, Valuation, Clustering, NLP, and PDF Reports."""

from src.etl.loader import run_etl
from src.analytics.ratios import compute_all_ratios
from src.analytics.screener.engine import export_screener_workbook
from src.analytics.peer import build_peer_intelligence
from src.analytics.valuation import generate_valuation_and_cashflow_reports
from src.analytics.clustering import run_statistical_clustering
from src.nlp.parser import parse_analysis_table
from src.nlp.pros_cons_generator import generate_pros_and_cons
from src.reports.pdf_generator import generate_all_reports


def main() -> None:
    print("[1/8] Running ETL pipeline (12 Excel files -> data/nifty100.db)...")
    run_etl()
    print("[2/8] Computing 30+ KPIs & Financial Health Scores (0-100)...")
    compute_all_ratios()
    print("[3/8] Running Investment Screener (6 presets -> output/screener_output.xlsx)...")
    export_screener_workbook()
    print("[4/8] Computing Peer Percentiles & 92 Radar Charts...")
    build_peer_intelligence()
    print("[5/8] Generating Valuation & Cash Flow Intelligence workbooks...")
    generate_valuation_and_cashflow_reports()
    print("[6/8] Running KMeans Clustering & Portfolio Stats...")
    run_statistical_clustering()
    print("[7/8] Running NLP Analysis Parser & Auto Pros/Cons Generator...")
    parse_analysis_table()
    generate_pros_and_cons()
    print("[8/8] Generating 92 Company Tearsheets, 11 Sector PDFs, Portfolio PDF & Docs...")
    generate_all_reports()
    print("DONE! All 23 deliverables built successfully.")


if __name__ == "__main__":
    main()
