"""Gemini tests.

Unit tests never call the live API. Integration is opt-in via
RUN_GEMINI_INTEGRATION=1 and a real cloud-ai/.env.
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000))


def test_models_requires_configuration(unconfigured_client) -> None:
    response = unconfigured_client.get("/api/v1/models")
    assert response.status_code == 503
    assert "Gemini is not configured" in response.json()["detail"]
