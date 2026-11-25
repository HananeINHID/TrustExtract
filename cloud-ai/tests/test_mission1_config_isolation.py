"""Fixed unit tests for pre-existing failures — Phase 2.1 (Mission 1).

Root cause of the original failures
-------------------------------------
``get_settings()`` is decorated with ``@lru_cache`` and reads the real
``cloud-ai/.env``.  When the FastAPI ``TestClient`` is created at module level
(``client = TestClient(app)``), it uses the cached Settings that already carries
a valid GEMINI_API_KEY and GEMINI_MODEL, making ``gemini_configured=True``.

Fix strategy
------------
Use FastAPI's ``dependency_overrides`` mechanism (provided by the
``unconfigured_client`` fixture from ``conftest.py``) to inject a Settings
instance with empty credentials — without touching the real ``.env`` and
without modifying ``get_settings`` or the lru_cache.

All three previously failing tests are now rewritten using this fixture.
No live Gemini call is made.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# Mission 1 fix: test_health_without_gemini_key
# ---------------------------------------------------------------------------


def test_health_without_gemini_key(unconfigured_client) -> None:
    """Health endpoint reports gemini_configured=False when key is absent."""
    response = unconfigured_client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["gemini_configured"] is False


# ---------------------------------------------------------------------------
# Mission 1 fix: test_models_requires_configuration
# ---------------------------------------------------------------------------


def test_models_requires_configuration(unconfigured_client) -> None:
    """GET /api/v1/models returns 503 when Gemini is not configured."""
    response = unconfigured_client.get("/api/v1/models")
    assert response.status_code == 503
    assert "Gemini is not configured" in response.json()["detail"]


# ---------------------------------------------------------------------------
# Mission 1 fix: test_extract_without_gemini_returns_explicit_error
# ---------------------------------------------------------------------------


def test_extract_without_gemini_returns_explicit_error(unconfigured_client) -> None:
    """POST /api/v1/extract returns 503 with an explicit message when unconfigured."""
    response = unconfigured_client.post(
        "/api/v1/extract/legacy",
        json={
            "document_id": "doc_001",
            "document_type": "employment_contract",
            "language": "fr",
            "pseudonymized_text": "PERSON_001 travaille chez COMPANY_001.",
            "privacy_review": {"status": "approved", "detected_entities_count": 2},
            "requested_fields": ["employee"],
        },
    )
    assert response.status_code == 503
    assert "Gemini is not configured" in response.json()["detail"]


# ---------------------------------------------------------------------------
# Extra: root endpoint still works (sanity)
# ---------------------------------------------------------------------------


def test_root_still_works(unconfigured_client) -> None:
    """Root endpoint is not gated on Gemini configuration."""
    response = unconfigured_client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "TrustExtract Cloud AI API"


# ---------------------------------------------------------------------------
# Extra: privacy gate still fires before configuration check
# ---------------------------------------------------------------------------


def test_extract_rejects_unapproved_even_when_unconfigured(unconfigured_client) -> None:
    """Privacy gate (403) fires before the Gemini configuration gate (503)."""
    response = unconfigured_client.post(
        "/api/v1/extract/legacy",
        json={
            "document_id": "doc_x",
            "document_type": "employment_contract",
            "language": "fr",
            "pseudonymized_text": "PERSON_001 travaille.",
            "privacy_review": {"status": "pending", "detected_entities_count": 1},
            "requested_fields": ["employee"],
        },
    )
    assert response.status_code == 403
