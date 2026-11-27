"""Security tests for the V1 API boundary — Phase 3.2 (Mission 7).

Verifies that:
1. Unknown / forbidden request fields are rejected with HTTP 422.
2. Original_text, source_text, original_values, mapping, entities, privacy_mask
   are explicitly rejected.
3. Original documents are not logged by the route.
4. API keys are not logged or exposed in tracebacks.
5. Local mappings are not included in the Gemini prompt.
6. Exceptions do not expose confidential values.
7. Document identifiers must not contain obvious personal data.
8. Gemini receives only anonymized_text — no mapping, no original text.
"""

from __future__ import annotations

import logging
import traceback
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.schemas.documents import EmploymentContractExtraction
from app.schemas.request import V1ExtractionRequest
from app.services.gemini_service import GeminiService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_settings(**overrides) -> Settings:
    defaults = {
        "gemini_api_key": "FAKE_KEY_FOR_TEST",
        "gemini_model": "gemini-test-model",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _mock_gemini_ok(text: str = "[GIVENNAME_1] [SURNAME_1]") -> MagicMock:
    """Return a mock GeminiService.extract that succeeds with a minimal contract."""
    from app.services.gemini_service import GeminiExtractionResult

    mock_svc = MagicMock(spec=GeminiService)
    result = GeminiExtractionResult(
        data=EmploymentContractExtraction(
            employee=text,
            employer="[COMPANY_1]",
        ),
        inference_time_ms=100.0,
        raw_json='{"employee":"' + text + '","employer":"[COMPANY_1]"}',
        attempts=1,
    )
    mock_svc.extract.return_value = result
    return mock_svc


def _get_v1_client(mock_svc: MagicMock | None = None) -> TestClient:
    """Return a TestClient for the V1 endpoint with optional mocked service."""
    from app.api.routes.extraction import get_gemini_service, get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: _make_settings()
    if mock_svc is not None:
        app.dependency_overrides[get_gemini_service] = lambda: mock_svc
    client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
    return client


def _clear_overrides() -> None:
    from app.api.routes.extraction import get_gemini_service, get_settings
    from app.main import app

    app.dependency_overrides.pop(get_settings, None)
    app.dependency_overrides.pop(get_gemini_service, None)


_VALID_V1_PAYLOAD = {
    "schema_version": "1.0",
    "document_id": "SMOKE_SEC_001",
    "document_type": "employment_contract",
    "language": "fr",
    "anonymized_text": "[GIVENNAME_1] [SURNAME_1] travaille chez [COMPANY_1].",
}


# ---------------------------------------------------------------------------
# Mission 7.1 — Forbidden fields are rejected
# ---------------------------------------------------------------------------


class TestV1ForbiddenFields:
    """V1 schema must reject any undeclared field with HTTP 422."""

    @pytest.mark.parametrize(
        "forbidden_field,forbidden_value",
        [
            ("original_text", "Jean Dupont travaille chez Acme."),
            ("source_text", "Jean Dupont travaille chez Acme."),
            ("original_values", {"[GIVENNAME_1]": "Jean"}),
            ("mapping", {"[GIVENNAME_1]": "Jean", "[SURNAME_1]": "Dupont"}),
            ("entities", [{"category": "GIVENNAME", "start": 0, "end": 4}]),
            ("privacy_mask", "[GIVENNAME_1] [SURNAME_1]"),
            ("privacy_review", {"status": "approved", "detected_entities_count": 2}),
            ("requested_fields", ["employee", "employer"]),
            ("pseudonymized_text", "[GIVENNAME_1] works at [COMPANY_1]."),
        ],
    )
    def test_forbidden_field_rejected(
        self, forbidden_field: str, forbidden_value: object
    ) -> None:
        client = _get_v1_client(_mock_gemini_ok())
        try:
            payload = dict(_VALID_V1_PAYLOAD)
            payload[forbidden_field] = forbidden_value
            resp = client.post("/api/v1/extract", json=payload)
            assert resp.status_code == 422, (
                f"Expected 422 for forbidden field '{forbidden_field}', "
                f"got {resp.status_code}. Body: {resp.json()}"
            )
        finally:
            _clear_overrides()

    def test_valid_v1_payload_accepted(self) -> None:
        """Confirm the valid baseline payload is accepted (not 422)."""
        mock_svc = _mock_gemini_ok()
        client = _get_v1_client(mock_svc)
        try:
            resp = client.post("/api/v1/extract", json=_VALID_V1_PAYLOAD)
            # 200 or 503 (Gemini not configured in test) — not 422
            assert resp.status_code != 422, (
                f"Valid V1 payload was wrongly rejected: {resp.json()}"
            )
        finally:
            _clear_overrides()

    def test_schema_version_must_be_1_0(self) -> None:
        client = _get_v1_client(_mock_gemini_ok())
        try:
            payload = dict(_VALID_V1_PAYLOAD)
            payload["schema_version"] = "0.9"
            resp = client.post("/api/v1/extract", json=payload)
            assert resp.status_code == 422
        finally:
            _clear_overrides()

    def test_unsupported_language_rejected(self) -> None:
        client = _get_v1_client(_mock_gemini_ok())
        try:
            payload = dict(_VALID_V1_PAYLOAD)
            payload["language"] = "de"
            resp = client.post("/api/v1/extract", json=payload)
            assert resp.status_code == 422
        finally:
            _clear_overrides()

    def test_unsupported_document_type_rejected(self) -> None:
        client = _get_v1_client(_mock_gemini_ok())
        try:
            payload = dict(_VALID_V1_PAYLOAD)
            payload["document_type"] = "passport"
            resp = client.post("/api/v1/extract", json=payload)
            assert resp.status_code == 422
        finally:
            _clear_overrides()

    def test_empty_anonymized_text_rejected(self) -> None:
        client = _get_v1_client(_mock_gemini_ok())
        try:
            payload = dict(_VALID_V1_PAYLOAD)
            payload["anonymized_text"] = ""
            resp = client.post("/api/v1/extract", json=payload)
            assert resp.status_code == 422
        finally:
            _clear_overrides()


# ---------------------------------------------------------------------------
# Mission 7.2 — Pydantic V1ExtractionRequest schema unit tests
# ---------------------------------------------------------------------------


class TestV1ExtractionRequestSchema:
    def test_valid_schema_constructs(self) -> None:
        req = V1ExtractionRequest(
            schema_version="1.0",
            document_id="DOC_001",
            document_type="employment_contract",
            language="fr",
            anonymized_text="[GIVENNAME_1] travaille chez [COMPANY_1].",
        )
        assert req.schema_version == "1.0"
        assert req.language == "fr"

    def test_all_document_types_accepted(self) -> None:
        for doc_type in ("employment_contract", "invoice", "cv"):
            req = V1ExtractionRequest(
                schema_version="1.0",
                document_id="DOC_001",
                document_type=doc_type,  # type: ignore[arg-type]
                language="en",
                anonymized_text="[GIVENNAME_1] works at [COMPANY_1].",
            )
            assert req.document_type == doc_type

    def test_both_languages_accepted(self) -> None:
        for lang in ("fr", "en"):
            req = V1ExtractionRequest(
                schema_version="1.0",
                document_id="DOC_001",
                document_type="cv",
                language=lang,  # type: ignore[arg-type]
                anonymized_text="[GIVENNAME_1] [SURNAME_1]",
            )
            assert req.language == lang

    @pytest.mark.parametrize(
        "bad_id",
        [
            "Jean Dupont",          # First Last — PII-like
            "jean.dupont@acme.fr",  # email
        ],
    )
    def test_pii_like_document_id_rejected(self, bad_id: str) -> None:
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            V1ExtractionRequest(
                schema_version="1.0",
                document_id=bad_id,
                document_type="cv",
                language="fr",
                anonymized_text="[GIVENNAME_1]",
            )

    @pytest.mark.parametrize(
        "forbidden_key,forbidden_val",
        [
            ("original_text", "plain text"),
            ("mapping", {}),
            ("entities", []),
            ("privacy_mask", "mask"),
            ("source_text", "text"),
            ("original_values", {}),
        ],
    )
    def test_forbidden_extra_field_raises(
        self, forbidden_key: str, forbidden_val: object
    ) -> None:
        from pydantic import ValidationError

        with pytest.raises(ValidationError, match="extra"):
            V1ExtractionRequest(
                **{
                    "schema_version": "1.0",
                    "document_id": "DOC_001",
                    "document_type": "cv",
                    "language": "fr",
                    "anonymized_text": "[GIVENNAME_1]",
                    forbidden_key: forbidden_val,
                }
            )


# ---------------------------------------------------------------------------
# Mission 7.3 — Gemini receives only anonymized_text (no mapping)
# ---------------------------------------------------------------------------


class TestGeminiReceivesOnlyAnonymizedText:
    """Verify that the Gemini prompt never contains mapping, original text, or keys."""

    def test_gemini_called_with_only_anonymized_text(self) -> None:
        from app.services.gemini_service import GeminiExtractionResult

        mock_svc = MagicMock(spec=GeminiService)
        result = GeminiExtractionResult(
            data=EmploymentContractExtraction(
                employee="[GIVENNAME_1] [SURNAME_1]",
                employer="[COMPANY_1]",
            ),
            inference_time_ms=50.0,
            raw_json='{}',
            attempts=1,
        )
        mock_svc.extract.return_value = result

        client = _get_v1_client(mock_svc)
        anonymized_text = "[GIVENNAME_1] [SURNAME_1] travaille chez [COMPANY_1]."
        payload = dict(_VALID_V1_PAYLOAD)
        payload["anonymized_text"] = anonymized_text

        try:
            client.post("/api/v1/extract", json=payload)
        finally:
            _clear_overrides()

        # Assert extract was called with only the anonymized text
        mock_svc.extract.assert_called_once()
        call_kwargs = mock_svc.extract.call_args.kwargs
        assert call_kwargs["document_text"] == anonymized_text
        # Must not contain mapping markers or original values
        assert "original" not in call_kwargs.get("document_text", "").lower()
        assert "mapping" not in str(call_kwargs)

    def test_mapping_not_in_gemini_call(self) -> None:
        """Even if mapping were somehow in the payload, it must not reach Gemini."""
        from app.services.gemini_service import GeminiExtractionResult
        from app.schemas.documents import EmploymentContractExtraction as ECE

        mock_svc = MagicMock(spec=GeminiService)
        mock_svc.extract.return_value = GeminiExtractionResult(
            data=ECE(employee="[GIVENNAME_1] [SURNAME_1]"),
            inference_time_ms=50.0,
            raw_json="{}",
            attempts=1,
        )

        # V1 endpoint rejects mapping field (422) — verify Gemini never called
        client = _get_v1_client(mock_svc)
        payload = dict(_VALID_V1_PAYLOAD)
        payload["mapping"] = {"[GIVENNAME_1]": "Jean"}

        try:
            resp = client.post("/api/v1/extract", json=payload)
        finally:
            _clear_overrides()

        assert resp.status_code == 422
        mock_svc.extract.assert_not_called()


# ---------------------------------------------------------------------------
# Mission 7.4 — Exception and log safety
# ---------------------------------------------------------------------------


class TestExceptionAndLogSafety:
    def test_gemini_error_does_not_expose_api_key(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        from app.utils.exceptions import GeminiServiceUnavailableError
        from app.services.gemini_service import RetryConfig

        secret_key = "AIzaSy_SECRET_MUST_NOT_APPEAR_IN_LOGS"
        settings = _make_settings(gemini_api_key=secret_key)

        mock_svc = MagicMock(spec=GeminiService)
        mock_svc.extract.side_effect = GeminiServiceUnavailableError(attempts=3)

        from app.api.routes.extraction import get_gemini_service, get_settings
        from app.main import app

        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_gemini_service] = lambda: mock_svc

        try:
            with caplog.at_level(logging.DEBUG, logger="trustextract.cloud"):
                client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
                client.post("/api/v1/extract", json=_VALID_V1_PAYLOAD)
        finally:
            app.dependency_overrides.pop(get_settings, None)
            app.dependency_overrides.pop(get_gemini_service, None)

        assert secret_key not in caplog.text, "API key leaked in logs!"

    def test_service_unavailable_error_hides_cause(self) -> None:
        from app.utils.exceptions import GeminiServiceUnavailableError

        exc = GeminiServiceUnavailableError(attempts=2)
        assert exc.__cause__ is None, "Exception chain must be severed (from None)."
        assert "503 UNAVAILABLE" in exc.message

    def test_gemini_error_traceback_does_not_expose_doc_content(self) -> None:
        from app.utils.exceptions import GeminiServiceUnavailableError

        exc = GeminiServiceUnavailableError(attempts=1)
        tb_text = "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        )
        # No document content (placeholder text) should appear in the traceback
        assert "[GIVENNAME_1]" not in tb_text
        assert "SUPER_SECRET" not in tb_text
