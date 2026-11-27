"""Error handling tests — Phase 2.1 (Mission 4).

Tests all error branches introduced in Phase 2.1:
- GeminiNotConfiguredError (503)
- GeminiAuthenticationError (503)
- GeminiQuotaExceededError (429)
- GeminiTimeoutError (504)
- GeminiEmptyResponseError (502)
- GeminiInvalidJSONError (502)
- GeminiSchemaValidationError (502)
- PseudonymIntegrityError (422)
- UnsupportedDocumentTypeError (422)
- PrivacyReviewRequiredError (403)

No live Gemini call is made.  GeminiService.extract is fully mocked.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.config import Settings
from app.pipelines.extraction import run_extraction
from app.schemas.documents import EmploymentContractExtraction
from app.services.gemini_service import GeminiService
from app.utils.exceptions import (
    GeminiAuthenticationError,
    GeminiEmptyResponseError,
    GeminiInvalidJSONError,
    GeminiNotConfiguredError,
    GeminiQuotaExceededError,
    GeminiSchemaValidationError,
    GeminiTimeoutError,
    PrivacyReviewRequiredError,
    PseudonymIntegrityError,
    TrustExtractError,
)


# ---------------------------------------------------------------------------
# Exception hierarchy tests
# ---------------------------------------------------------------------------


class TestExceptionHierarchy:
    """All domain errors inherit from TrustExtractError."""

    def test_not_configured_is_trust_extract_error(self) -> None:
        exc = GeminiNotConfiguredError()
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 503
        assert "Gemini is not configured" in exc.message

    def test_auth_error_is_trust_extract_error(self) -> None:
        exc = GeminiAuthenticationError()
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 503
        assert "authentication" in exc.message.lower()
        # Key must not be in the message
        assert "GEMINI_API_KEY" not in exc.message or "check" in exc.message.lower()

    def test_quota_error_status_429(self) -> None:
        exc = GeminiQuotaExceededError()
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 429

    def test_timeout_error_status_504(self) -> None:
        exc = GeminiTimeoutError()
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 504

    def test_empty_response_status_502(self) -> None:
        exc = GeminiEmptyResponseError()
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 502

    def test_invalid_json_status_502(self) -> None:
        exc = GeminiInvalidJSONError(line=2, column=3)
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 502
        assert "line 2, column 3" in exc.message

    def test_invalid_json_without_detail(self) -> None:
        exc = GeminiInvalidJSONError()
        assert "not valid JSON" in exc.message

    def test_schema_validation_status_502(self) -> None:
        exc = GeminiSchemaValidationError("EmploymentContractExtraction", error_count=1)
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 502
        assert "EmploymentContractExtraction" in exc.message

    def test_pseudonym_integrity_status_422(self) -> None:
        exc = PseudonymIntegrityError(["FAKE_001 not found"])
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 422
        assert exc.violation_count == 1
        assert "FAKE_001" not in exc.message

    def test_pseudonym_integrity_reports_count_without_messages(self) -> None:
        violations = [f"viol_{i}" for i in range(10)]
        exc = PseudonymIntegrityError(violations)
        assert "10 violations" in exc.message
        assert "viol_0" not in exc.message

    def test_privacy_review_status_403(self) -> None:
        exc = PrivacyReviewRequiredError()
        assert isinstance(exc, TrustExtractError)
        assert exc.status_code == 403


# ---------------------------------------------------------------------------
# GeminiService._handle_genai_exception mapping tests
# ---------------------------------------------------------------------------


class TestExceptionMapping:
    """GeminiService._handle_genai_exception maps raw exceptions correctly."""

    def _call(self, message: str) -> None:
        """Simulate an exception from the Gemini SDK."""
        raw = RuntimeError(message)
        GeminiService._handle_genai_exception(raw, 100.0)

    def test_401_maps_to_auth_error(self) -> None:
        with pytest.raises(GeminiAuthenticationError):
            self._call("HTTP 401 Unauthorized")

    def test_403_maps_to_auth_error(self) -> None:
        with pytest.raises(GeminiAuthenticationError):
            self._call("403 Permission denied")

    def test_unauthenticated_maps_to_auth_error(self) -> None:
        with pytest.raises(GeminiAuthenticationError):
            self._call("UNAUTHENTICATED: bad credentials")

    def test_429_maps_to_quota_error(self) -> None:
        with pytest.raises(GeminiQuotaExceededError):
            self._call("429 Too Many Requests")

    def test_quota_keyword_maps_to_quota_error(self) -> None:
        with pytest.raises(GeminiQuotaExceededError):
            self._call("RESOURCE_EXHAUSTED: quota exceeded")

    def test_timeout_maps_to_timeout_error(self) -> None:
        with pytest.raises(GeminiTimeoutError):
            self._call("Request timed out after 30s")

    def test_deadline_maps_to_timeout_error(self) -> None:
        with pytest.raises(GeminiTimeoutError):
            self._call("DEADLINE_EXCEEDED: deadline exceeded")

    def test_unknown_maps_to_generic_502(self) -> None:
        with pytest.raises(TrustExtractError) as exc_info:
            self._call("some unknown internal error")
        assert exc_info.value.status_code == 502


# ---------------------------------------------------------------------------
# GeminiService.extract error path tests (mocked client)
# ---------------------------------------------------------------------------


class TestGeminiServiceExtractErrors:
    """Test extract() error branches with a mocked google.genai client."""

    def _make_service(self) -> GeminiService:
        settings = Settings(gemini_api_key="fake-key", gemini_model="fake-model")
        svc = GeminiService(settings, sleep_fn=lambda _: None)
        return svc

    def _mock_client_response(self, svc: GeminiService, text: str | None):
        """Install a mock client whose generate_content returns a fake response."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = text
        mock_client.models.generate_content.return_value = mock_response
        svc._client = mock_client
        return mock_client

    def test_empty_response_raises_empty_error(self) -> None:
        svc = self._make_service()
        self._mock_client_response(svc, "")
        with pytest.raises(GeminiEmptyResponseError):
            svc.extract(
                document_text="PERSON_001 est recruté.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

    def test_none_response_raises_empty_error(self) -> None:
        svc = self._make_service()
        self._mock_client_response(svc, None)
        with pytest.raises(GeminiEmptyResponseError):
            svc.extract(
                document_text="PERSON_001 est recruté.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

    def test_invalid_json_raises_json_error(self) -> None:
        svc = self._make_service()
        self._mock_client_response(svc, "this is not JSON {{{")
        with pytest.raises(GeminiInvalidJSONError):
            svc.extract(
                document_text="PERSON_001 est recruté.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

    def test_valid_json_invalid_schema_raises_schema_error(self) -> None:
        svc = self._make_service()
        # JSON valid but doesn't match EmploymentContractExtraction
        self._mock_client_response(svc, '{"completely_wrong_field": 42}')
        # Pydantic will accept extra fields with default None, so we simulate
        # a schema that rejects the response
        from pydantic import BaseModel, field_validator

        class StrictSchema(BaseModel):
            required_field: str  # required, no default

        with pytest.raises(GeminiSchemaValidationError):
            svc.extract(
                document_text="PERSON_001 est recruté.",
                prompt_template_file="contract_extraction.txt",
                response_schema=StrictSchema,
            )

    def test_sdk_auth_exception_maps_correctly(self) -> None:
        svc = self._make_service()
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("HTTP 401 Unauthorized")
        svc._client = mock_client
        with pytest.raises(GeminiAuthenticationError):
            svc.extract(
                document_text="PERSON_001 est recruté.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

    def test_sdk_quota_exception_maps_correctly(self) -> None:
        svc = self._make_service()
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("429 quota exceeded")
        svc._client = mock_client
        with pytest.raises(GeminiQuotaExceededError):
            svc.extract(
                document_text="PERSON_001 est recruté.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

    def test_sdk_timeout_exception_maps_correctly(self) -> None:
        svc = self._make_service()
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("Request timed out")
        svc._client = mock_client
        with pytest.raises(GeminiTimeoutError):
            svc.extract(
                document_text="PERSON_001 est recruté.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

    def test_successful_extraction_returns_result(self) -> None:
        svc = self._make_service()
        valid_json = EmploymentContractExtraction(
            employee="PERSON_001", employer="COMPANY_001"
        ).model_dump_json()
        self._mock_client_response(svc, valid_json)
        result = svc.extract(
            document_text="PERSON_001 travaille chez COMPANY_001.",
            prompt_template_file="contract_extraction.txt",
            response_schema=EmploymentContractExtraction,
        )
        assert result.data.employee == "PERSON_001"
        assert result.inference_time_ms >= 0


# ---------------------------------------------------------------------------
# FastAPI route error responses (mocked service, unconfigured_client fixture)
# ---------------------------------------------------------------------------


class TestFastAPIErrorRoutes:
    """HTTP error responses for all error types via FastAPI TestClient."""

    def _make_app_with_mocked_gemini(self, side_effect):
        """Return a TestClient whose GeminiService.extract raises side_effect."""
        from app.api.routes.extraction import get_gemini_service, get_settings
        from app.config import Settings
        from app.main import app
        from fastapi.testclient import TestClient

        # Unconfigured settings so the config gate does not trigger
        configured_settings = Settings(gemini_api_key="fake-key", gemini_model="fake-model")

        mock_svc = MagicMock(spec=GeminiService)
        mock_svc.extract.side_effect = side_effect

        app.dependency_overrides[get_settings] = lambda: configured_settings
        app.dependency_overrides[get_gemini_service] = lambda: mock_svc
        client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
        return client, app

    def _cleanup(self, app) -> None:
        from app.api.routes.extraction import get_gemini_service, get_settings

        app.dependency_overrides.pop(get_settings, None)
        app.dependency_overrides.pop(get_gemini_service, None)

    def _post_extract(self, client):
        return client.post(
            "/api/v1/extract/legacy",
            json={
                "document_id": "doc_err",
                "document_type": "employment_contract",
                "language": "fr",
                "pseudonymized_text": "PERSON_001 travaille chez COMPANY_001.",
                "privacy_review": {"status": "approved", "detected_entities_count": 2},
                "requested_fields": ["employee"],
            },
        )

    def test_auth_error_returns_503(self) -> None:
        client, app = self._make_app_with_mocked_gemini(GeminiAuthenticationError())
        try:
            response = self._post_extract(client)
            assert response.status_code == 503
            assert "authentication" in response.json()["detail"].lower()
        finally:
            self._cleanup(app)

    def test_quota_error_returns_429(self) -> None:
        client, app = self._make_app_with_mocked_gemini(GeminiQuotaExceededError())
        try:
            response = self._post_extract(client)
            assert response.status_code == 429
        finally:
            self._cleanup(app)

    def test_timeout_error_returns_504(self) -> None:
        client, app = self._make_app_with_mocked_gemini(GeminiTimeoutError())
        try:
            response = self._post_extract(client)
            assert response.status_code == 504
        finally:
            self._cleanup(app)

    def test_empty_response_returns_502(self) -> None:
        client, app = self._make_app_with_mocked_gemini(GeminiEmptyResponseError())
        try:
            response = self._post_extract(client)
            assert response.status_code == 502
        finally:
            self._cleanup(app)

    def test_invalid_json_returns_502(self) -> None:
        client, app = self._make_app_with_mocked_gemini(GeminiInvalidJSONError())
        try:
            response = self._post_extract(client)
            assert response.status_code == 502
            assert "not valid JSON" in response.json()["detail"]
        finally:
            self._cleanup(app)

    def test_schema_validation_error_returns_502(self) -> None:
        client, app = self._make_app_with_mocked_gemini(
            GeminiSchemaValidationError("EmploymentContractExtraction", error_count=1)
        )
        try:
            response = self._post_extract(client)
            assert response.status_code == 502
        finally:
            self._cleanup(app)

    def test_unsupported_type_returns_422(self, unconfigured_client) -> None:
        """UnsupportedDocumentTypeError → 422 (no Gemini call needed)."""
        from app.api.routes.extraction import get_settings
        from app.config import Settings
        from app.main import app
        from fastapi.testclient import TestClient

        configured_settings = Settings(gemini_api_key="fake-key", gemini_model="fake-model")
        app.dependency_overrides[get_settings] = lambda: configured_settings
        try:
            client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000))
            response = client.post(
                "/api/v1/extract/legacy",
                json={
                    "document_id": "doc_x",
                    "document_type": "unknown_type",
                    "language": "fr",
                    "pseudonymized_text": "PERSON_001 est là.",
                    "privacy_review": {"status": "approved", "detected_entities_count": 1},
                    "requested_fields": ["employee"],
                },
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.pop(get_settings, None)
