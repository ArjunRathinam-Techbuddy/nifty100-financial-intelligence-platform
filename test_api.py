"""FastAPI endpoint verification tests (10+ test cases)."""

from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_health_endpoint():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["db_row_counts"]["companies"] == 92


def test_companies_list_and_profile():
    r = client.get("/api/v1/companies")
    assert r.status_code == 200
    assert len(r.json()) == 92

    r_tcs = client.get("/api/v1/companies/TCS")
    assert r_tcs.status_code == 200
    assert r_tcs.json()["company"]["id"] == "TCS"


def test_invalid_ticker_returns_404():
    r = client.get("/api/v1/companies/INVALIDTICKER99")
    assert r.status_code == 404


def test_statements_and_ratios_endpoints():
    for ep in ["/pl", "/bs", "/cashflow", "/ratios", "/market-cap", "/documents"]:
        url = f"/api/v1/market-cap/TCS" if ep == "/market-cap" else f"/api/v1/companies/TCS{ep}"
        r = client.get(url)
        assert r.status_code == 200
        assert len(r.json()) >= 5


def test_screener_sectors_and_peers():
    r_scr = client.get("/api/v1/screener?min_roe=15&max_de=1")
    assert r_scr.status_code == 200
    for row in r_scr.json():
        assert row["return_on_equity_pct"] >= 15.0

    r_sec = client.get("/api/v1/sectors")
    assert r_sec.status_code == 200
    assert len(r_sec.json()) == 11

    r_peer = client.get("/api/v1/peers/IT Services")
    assert r_peer.status_code == 200
