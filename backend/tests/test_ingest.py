from fastapi.testclient import TestClient

from app.config import settings
from app.db import init_db
from app.main import app

init_db()
client = TestClient(app)


def test_ingest_auth_and_validation():
    # Missing key -> 401
    r1 = client.post("/api/ingest", json={"v": 2, "device_id": "TEST-1"})
    assert r1.status_code == 401

    # Wrong key -> 401
    r2 = client.post(
        "/api/ingest",
        headers={"X-API-Key": "wrong-key"},
        json={"v": 2, "device_id": "TEST-1"},
    )
    assert r2.status_code == 401

    # Bad body (v != 2) -> 422
    r3 = client.post(
        "/api/ingest",
        headers={"X-API-Key": settings.INGEST_API_KEY},
        json={"v": 1, "device_id": "TEST-1"},
    )
    assert r3.status_code == 422


def test_ingest_valid_payload():
    r = client.post(
        "/api/ingest",
        headers={"X-API-Key": settings.INGEST_API_KEY},
        json={
            "v": 2,
            "device_id": "TEST-NODE-1",
            "h1_cm": 1.5,
            "h2_cm": 1.5,
            "us1_status": "OK",
            "us2_status": "OK",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["node_id"] == "TEST-NODE-1"
    assert data["state"] == "normal"
