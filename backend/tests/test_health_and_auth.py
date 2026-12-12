from fastapi.testclient import TestClient

from app.auth.firebase import get_current_user
from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["sqlite"]["status"] == "ok"
    assert body["chromadb"]["status"] == "ok"
    assert "ollama" in body
    assert "firebase_admin" in body


def test_protected_dashboard_requires_auth():
    resp = client.get("/api/dashboard/summary")
    assert resp.status_code == 401


def test_protected_dashboard_with_verified_user():
    app.dependency_overrides[get_current_user] = lambda: {
        "uid": "test-uid-123",
        "email": "engineer@econexus.local",
        "name": "Test Engineer",
    }
    try:
        resp = client.get("/api/dashboard/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["data_label"] == "SIMULATED"
        assert body["user"]["uid"] == "test-uid-123"
    finally:
        app.dependency_overrides.clear()
