.PHONY: load ratios analytics report dashboard api test clean all

load:
	python3 -m src.etl.loader

ratios:
	python3 -m src.analytics.ratios

analytics:
	python3 -c "from src.analytics.screener.engine import export_screener_workbook; from src.analytics.peer import build_peer_intelligence; from src.analytics.valuation import generate_valuation_and_cashflow_reports; from src.analytics.clustering import run_statistical_clustering; from src.nlp.parser import parse_analysis_table; from src.nlp.pros_cons_generator import generate_pros_and_cons; export_screener_workbook(); build_peer_intelligence(); generate_valuation_and_cashflow_reports(); run_statistical_clustering(); parse_analysis_table(); generate_pros_and_cons()"

report:
	python3 -m src.reports.pdf_generator

dashboard:
	streamlit run src/dashboard/app.py --server.port 8501

api:
	uvicorn src.api.main:app --host 0.0.0.0 --port 8000

test:
	pytest tests/ -v --html=reports/pytest_report.html --self-contained-html

all: load ratios analytics report

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
