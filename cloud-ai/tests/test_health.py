from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root() -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "TrustExtract Cloud AI API"
    assert body["version"] == "0.1.0"


def test_health_without_gemini_key(unconfigured_client) -> None:
    response = unconfigured_client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["gemini_configured"] is False
