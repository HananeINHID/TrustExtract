"""Regression checks for the local academic HTTP boundary, using only fakes."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from google.genai.errors import ServerError

from app.api.routes import extraction
from app.config import Settings, get_settings
from app.main import app
from app.schemas.documents import CVExtraction
from app.services.gemini_rate_limit import GeminiRateLimiter
from app.services.gemini_service import GeminiExtractionResult, GeminiService

_MARKER = "SYNTHETIC_PRIVATE_CANARY"
_REQUEST = {
    "schema_version": "1.0",
    "document_id": "doc_" + _MARKER,
    "document_type": "cv",
    "language": "en",
    "anonymized_text": "Candidate: [GIVENNAME_1]",
}


@pytest.fixture
def local_http(monkeypatch):
    settings = Settings(
        _env_file=None, app_env="development", gemini_api_key="fake", gemini_model="fake",
        gemini_retry_jitter_ratio=0,
    )
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)
    return TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000)), settings


def test_http_services_share_limiter_and_pace_retries(local_http, monkeypatch):
    _, settings = local_http
    now = 0.0
    starts = []
    instances = []
    outcomes = iter([ServerError(503, {"error": {"status": "UNAVAILABLE"}}), "{}", "{}"])

    def clock():
        return now

    def sleep(seconds):
        nonlocal now
        now += seconds

    def build_limit(rpm):
        instances.append(rpm)
        return GeminiRateLimiter(rpm, clock=clock, sleep=sleep)

    def generate_content(**_):
        starts.append(now)
        sleep(0.25)
        outcome = next(outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(text=outcome)

    limiter = extraction._http_rate_limiter
    limiter.cache_clear()
    monkeypatch.setattr(extraction, "GeminiRateLimiter", build_limit)
    try:
        first = extraction.get_gemini_service(settings)
        second = extraction.get_gemini_service(settings)
        assert first is not second
        assert first._rate_limiter is second._rate_limiter
        assert instances == [6]
        stub = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
        for service in (first, second):
            monkeypatch.setattr(service, "_client_or_raise", lambda: stub)
            monkeypatch.setattr(service, "_clock_fn", clock)
            monkeypatch.setattr(service, "_sleep_fn", sleep)
            monkeypatch.setattr(service, "_random_fn", lambda: 0.5)
        kwargs = dict(document_text="[GIVENNAME_1]", prompt_template_file="cv_extraction.txt",
                      response_schema=CVExtraction)
        retried = first.extract(**kwargs)
        next_result = second.extract(**kwargs)
        assert starts == [0, 10, 20]
        assert retried.attempts == 2 and next_result.attempts == 1
        assert retried.inference_time_ms == pytest.approx(1500)
        assert retried.rate_limit_wait_ms == pytest.approx(8750)
        assert next_result.rate_limit_wait_ms == pytest.approx(9750)
    finally:
        limiter.cache_clear()


@pytest.mark.parametrize("host,peer,headers", [
    ("localhost", "192.0.2.1", {}),
    ("example.test", "127.0.0.1", {}),
    ("localhost", "127.0.0.1", {"X-Forwarded-For": "127.0.0.1"}),
    ("localhost", "127.0.0.1", {"Forwarded": "for=127.0.0.1"}),
    ("localhost", "127.0.0.1", {"Origin": "https://example.test"}),
])
def test_nonlocal_requests_fail_before_service_resolution(local_http, monkeypatch, host, peer, headers):
    dependency = Mock(return_value=object())
    monkeypatch.setitem(app.dependency_overrides, extraction.get_gemini_service, lambda: dependency())
    client = TestClient(app, base_url=f"http://{host}", client=(peer, 50000))
    response = client.post("/api/v1/extract", json=_REQUEST, headers=headers)
    assert response.status_code == 403
    dependency.assert_not_called()


@pytest.mark.parametrize("env", ["production", "staging", "prod"])
def test_nonlocal_environments_disable_all_gemini_routes(local_http, monkeypatch, env):
    client, settings = local_http
    monkeypatch.setattr(settings, "app_env", env)
    monkeypatch.setattr(settings, "enable_legacy_endpoint", True)
    dependency = Mock(return_value=object())
    monkeypatch.setitem(app.dependency_overrides, extraction.get_gemini_service, lambda: dependency())
    assert client.post("/api/v1/extract", json=_REQUEST).status_code == 404
    assert client.post("/api/v1/extract/legacy", json={}).status_code == 404
    assert client.get("/api/v1/models").status_code == 404
    assert client.get("/health").json()["gemini_configured"] is False
    dependency.assert_not_called()


@pytest.mark.parametrize("legacy", [False, True])
def test_partial_extraction_diagnostics_are_safe(local_http, monkeypatch, caplog, legacy):
    client, _ = local_http
    text = f"{_MARKER} GIVENNAME_1]"
    service = Mock(spec=GeminiService)
    service.extract.return_value = GeminiExtractionResult(
        data=CVExtraction(candidate=text), inference_time_ms=1, raw_json="{}",
    )
    monkeypatch.setitem(app.dependency_overrides, extraction.get_gemini_service, lambda: service)
    if legacy:
        payload = {key: _REQUEST[key] for key in ("document_id", "document_type", "language")}
        payload.update(
            pseudonymized_text="PERSON_001",
            privacy_review={"status": "approved", "detected_entities_count": 1},
            requested_fields=["candidate"],
        )
        response = client.post("/api/v1/extract/legacy", json=payload)
    else:
        response = client.post("/api/v1/extract", json=_REQUEST, headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.json()["status"] == "partial"
    warnings = response.json()["warnings"]
    assert any("MALFORMED_PLACEHOLDER" in warning for warning in warnings)
    assert all(_MARKER not in warning and text not in warning for warning in warnings)
    assert _MARKER not in caplog.text
    assert "violation_count=" in caplog.text


def test_unknown_validation_keys_and_unexpected_errors_are_sanitized(local_http, monkeypatch, caplog):
    client, _ = local_http
    response = client.post("/api/v1/extract", json={**_REQUEST, _MARKER: _MARKER})
    assert response.status_code == 422
    assert {"type": "extra_forbidden", "loc": ["body", "[redacted]"],
            "msg": "Invalid request field."} in response.json()["detail"]
    assert _MARKER not in response.text

    service = Mock(spec=GeminiService)
    service.extract.side_effect = RuntimeError(_MARKER)
    monkeypatch.setitem(app.dependency_overrides, extraction.get_gemini_service, lambda: service)
    response = client.post("/api/v1/extract", json=_REQUEST)
    assert response.status_code == 500
    assert response.json()["detail"] == "Internal service error."
    assert _MARKER not in caplog.text
    assert "INTERNAL_ERROR" in caplog.text
