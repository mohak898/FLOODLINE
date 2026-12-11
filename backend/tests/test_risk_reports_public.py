from unittest.mock import patch
from fastapi.testclient import TestClient

from app.db import SessionLocal, init_db
from app.main import app
from app.seed import seed_all

init_db()
with SessionLocal() as db:
    seed_all(db)

client = TestClient(app)


def test_drain_risk_ranking():
    with patch("app.routers.risk.get_next_24h_precip_mm", return_value=(25.0, "ok")):
        r = client.get("/api/drains/risk?limit=20")
        assert r.status_code == 200
        data = r.json()
        assert data["weather_status"] == "ok"
        assert len(data["drains"]) == 20
        risks = [d["risk"] for d in data["drains"]]
        assert risks == sorted(risks, reverse=True)


def test_report_create_and_reopen():
    r1 = client.post(
        "/api/reports",
        data={"lat": "12.9716", "lng": "77.5946", "description": "Blocked grate near metro"},
    )
    assert r1.status_code == 200
    rep = r1.json()
    assert rep["status"] == "open"

    r2 = client.post(f"/api/reports/{rep['id']}/reopen")
    assert r2.status_code == 200
    assert r2.json()["status"] == "reopened"
    assert r2.json()["reopened_count"] == 1


def test_public_stats_shape():
    r = client.get("/api/public/stats")
    assert r.status_code == 200
    data = r.json()
    for key in ("alerts_total", "alerts_by_level", "workorders_by_status", "verified_rate", "latest_verified"):
        assert key in data
