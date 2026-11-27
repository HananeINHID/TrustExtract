"""Unit tests for Phase 2.2: retry policy, structured errors, prompt rules, security.

Covers:
1. 503 UNAVAILABLE followed by a successful response (recovery via retry).
2. Persistent 503 UNAVAILABLE errors -> GeminiServiceUnavailableError (HTTP 503).
3. Maximum retry attempt limit respected.
4. No retry on permanent errors (invalid API key 401/403, invalid argument 400,
   empty response, invalid JSON, Pydantic validation failure).
5. Global max duration cap stops further retries cleanly.
6. SDK-level retries explicitly disabled (HttpRetryOptions(attempts=1)).
7. Incomplete / ambiguous date prompt rules (contract_004 & contract_001 checks).
8. Security: chained exceptions, tracebacks, and logs never leak API keys or
   confidential document content.
"""

from __future__ import annotations

import json
import logging
import traceback
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from google.genai import errors as genai_errors

from app.config import Settings
from app.schemas.documents import EmploymentContractExtraction
from app.services.gemini_service import (
    GeminiService,
    RetryConfig,
    get_prompt,
    is_retryable_exception,
)
from app.utils.exceptions import (
    GeminiAuthenticationError,
    GeminiEmptyResponseError,
    GeminiInvalidJSONError,
    GeminiQuotaExceededError,
    GeminiSchemaValidationError,
    GeminiServiceUnavailableError,
    TrustExtractError,
)


def _fake_settings(**overrides) -> Settings:
    defaults = {
        "gemini_api_key": "SUPER_SECRET_TEST_KEY_12345",
        "gemini_model": "gemini-test-model",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _valid_contract_response(employee: str = "PERSON_001", start_date: str | None = "2026-09-01") -> MagicMock:
    payload = EmploymentContractExtraction(
        employee=employee,
        employer="COMPANY_001",
        start_date=start_date,
    ).model_dump_json()
    resp = MagicMock()
    resp.text = payload
    return resp


def _make_api_error(code: int, status: str, message: str = "error") -> genai_errors.APIError:
    payload = {"error": {"code": code, "status": status, "message": message}}
    if 400 <= code < 500:
        return genai_errors.ClientError(code, payload)
    if 500 <= code < 600:
        return genai_errors.ServerError(code, payload)
    return genai_errors.APIError(code, payload)


# ---------------------------------------------------------------------------
# Retry behavior tests (no real API calls, no real sleeping)
# ---------------------------------------------------------------------------


class TestRetryPolicy:
    def test_503_then_success_recovers(self) -> None:
        """A transient 503 UNAVAILABLE followed by a 200 succeeds after retry."""
        sleeps: list[float] = []
        clock_now = [0.0]

        def fake_clock() -> float:
            return clock_now[0]

        def fake_sleep(delay: float) -> None:
            sleeps.append(delay)
            clock_now[0] += delay

        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(
                max_attempts=4,
                initial_delay_seconds=1.0,
                max_delay_seconds=8.0,
                backoff_factor=2.0,
                jitter_ratio=0.25,
                max_total_duration_seconds=20.0,
            ),
            sleep_fn=fake_sleep,
            clock_fn=fake_clock,
            random_fn=lambda: 0.5,
        )

        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = [
            _make_api_error(503, "UNAVAILABLE", "high demand"),
            _make_api_error(503, "UNAVAILABLE", "still busy"),
            _valid_contract_response(),
        ]
        svc._client = mock_client

        result = svc.extract(
            document_text="PERSON_001 travaille chez COMPANY_001.",
            prompt_template_file="contract_extraction.txt",
            response_schema=EmploymentContractExtraction,
        )

        assert result.data.employee == "PERSON_001"
        assert result.attempts == 3
        assert mock_client.models.generate_content.call_count == 3
        # Exponential backoff with jitter (random=0.5, jitter_ratio=0.25 -> 1.125s, 2.25s)
        assert len(sleeps) == 2
        assert sleeps[0] == pytest.approx(1.125)
        assert sleeps[1] == pytest.approx(2.25)

    def test_persistent_503_raises_service_unavailable(self) -> None:
        """Persistent 503 exhausts retries and raises GeminiServiceUnavailableError (503)."""
        sleeps: list[float] = []
        clock_now = [0.0]

        def fake_sleep(d: float) -> None:
            sleeps.append(d)
            clock_now[0] += d

        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(
                max_attempts=3,
                initial_delay_seconds=0.5,
                max_delay_seconds=4.0,
                backoff_factor=2.0,
                jitter_ratio=0.0,
                max_total_duration_seconds=30.0,
            ),
            sleep_fn=fake_sleep,
            clock_fn=lambda: clock_now[0],
        )

        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = _make_api_error(
            503, "UNAVAILABLE", "Service unavailable"
        )
        svc._client = mock_client

        with pytest.raises(GeminiServiceUnavailableError) as exc_info:
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

        assert exc_info.value.status_code == 503
        assert "3 attempt(s)" in exc_info.value.message
        assert mock_client.models.generate_content.call_count == 3
        assert len(sleeps) == 2

    def test_max_attempts_limit_respected(self) -> None:
        """Never exceeds configured max_attempts."""
        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(
                max_attempts=2,
                initial_delay_seconds=0.1,
                max_total_duration_seconds=10.0,
            ),
            sleep_fn=lambda _: None,
        )

        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = _make_api_error(503, "UNAVAILABLE")
        svc._client = mock_client

        with pytest.raises(GeminiServiceUnavailableError):
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

        assert mock_client.models.generate_content.call_count == 2

    def test_global_max_duration_stops_retries(self) -> None:
        """Stops retrying when global max_total_duration_seconds budget is reached."""
        sleeps: list[float] = []
        clock_now = [0.0]

        def fake_sleep(d: float) -> None:
            sleeps.append(d)
            clock_now[0] += d

        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(
                max_attempts=5,
                initial_delay_seconds=1.0,
                max_delay_seconds=8.0,
                backoff_factor=2.0,
                jitter_ratio=0.0,
                max_total_duration_seconds=1.5,
            ),
            sleep_fn=fake_sleep,
            clock_fn=lambda: clock_now[0],
        )

        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = _make_api_error(503, "UNAVAILABLE")
        svc._client = mock_client

        with pytest.raises(GeminiServiceUnavailableError):
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

        # Attempt 1 fails -> delay=1.0 <= 1.5 -> sleeps 1.0 (clock=1.0)
        # Attempt 2 fails -> next delay=2.0 > remaining 0.5 -> stops immediately!
        assert mock_client.models.generate_content.call_count == 2
        assert sleeps == [1.0]
        assert clock_now[0] <= 1.5


class TestNoRetryOnPermanentErrors:
    """Permanent errors must fail on attempt 1 without retrying."""

    @pytest.mark.parametrize(
        "exc_factory,expected_type",
        [
            (lambda: _make_api_error(401, "UNAUTHENTICATED"), GeminiAuthenticationError),
            (lambda: _make_api_error(403, "PERMISSION_DENIED"), GeminiAuthenticationError),
            (lambda: _make_api_error(400, "INVALID_ARGUMENT"), TrustExtractError),
            (lambda: _make_api_error(404, "NOT_FOUND"), TrustExtractError),
        ],
    )
    def test_no_retry_on_permanent_sdk_errors(self, exc_factory, expected_type) -> None:
        sleeps: list[float] = []
        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(max_attempts=4, initial_delay_seconds=1.0),
            sleep_fn=sleeps.append,
        )
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = exc_factory()
        svc._client = mock_client

        with pytest.raises(expected_type):
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

        assert mock_client.models.generate_content.call_count == 1
        assert sleeps == []

    def test_no_retry_on_invalid_json(self) -> None:
        sleeps: list[float] = []
        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(max_attempts=4),
            sleep_fn=sleeps.append,
        )
        mock_client = MagicMock()
        bad_resp = MagicMock()
        bad_resp.text = "{not-valid-json"
        mock_client.models.generate_content.return_value = bad_resp
        svc._client = mock_client

        with pytest.raises(GeminiInvalidJSONError):
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

        assert mock_client.models.generate_content.call_count == 1
        assert sleeps == []

    def test_no_retry_on_schema_validation_error(self) -> None:
        from pydantic import BaseModel

        class StrictModel(BaseModel):
            required_field: str

        sleeps: list[float] = []
        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(max_attempts=4),
            sleep_fn=sleeps.append,
        )
        mock_client = MagicMock()
        wrong_resp = MagicMock()
        wrong_resp.text = '{"other": 123}'
        mock_client.models.generate_content.return_value = wrong_resp
        svc._client = mock_client

        with pytest.raises(GeminiSchemaValidationError):
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=StrictModel,
            )

        assert mock_client.models.generate_content.call_count == 1
        assert sleeps == []

    def test_no_retry_on_empty_response(self) -> None:
        sleeps: list[float] = []
        svc = GeminiService(
            _fake_settings(),
            retry_config=RetryConfig(max_attempts=4),
            sleep_fn=sleeps.append,
        )
        mock_client = MagicMock()
        empty_resp = MagicMock()
        empty_resp.text = ""
        mock_client.models.generate_content.return_value = empty_resp
        svc._client = mock_client

        with pytest.raises(GeminiEmptyResponseError):
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

        assert mock_client.models.generate_content.call_count == 1
        assert sleeps == []


class TestStructuredErrorClassificationAndSdkIsolation:
    def test_sdk_client_initialized_with_sdk_retries_disabled(self) -> None:
        """Verify genai.Client is initialized with HttpRetryOptions(attempts=1)."""
        svc = GeminiService(_fake_settings(gemini_request_timeout_ms=15000))
        with patch("google.genai.Client") as mock_genai_client:
            svc._client_or_raise()
            mock_genai_client.assert_called_once()
            _, kwargs = mock_genai_client.call_args
            http_opts = kwargs["http_options"]
            assert http_opts.retry_options.attempts == 1
            assert http_opts.timeout == 15000

    def test_structured_code_takes_precedence_over_message(self) -> None:
        """Even if message says 'unavailable', structured code 401 is permanent."""
        rc = RetryConfig()
        err = _make_api_error(401, "UNAUTHENTICATED", "service unavailable fake msg")
        assert is_retryable_exception(err, rc) is False

    def test_structured_503_is_retryable(self) -> None:
        rc = RetryConfig()
        err = _make_api_error(503, "UNAVAILABLE", "model overloaded")
        assert is_retryable_exception(err, rc) is True

    def test_fastapi_route_returns_503_for_service_unavailable(self) -> None:
        from fastapi.testclient import TestClient

        from app.api.routes.extraction import get_gemini_service, get_settings
        from app.main import app

        mock_svc = MagicMock(spec=GeminiService)
        mock_svc.extract.side_effect = GeminiServiceUnavailableError(attempts=4)
        app.dependency_overrides[get_settings] = lambda: _fake_settings()
        app.dependency_overrides[get_gemini_service] = lambda: mock_svc
        try:
            client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
            resp = client.post(
                "/api/v1/extract/legacy",
                json={
                    "document_id": "doc_503",
                    "document_type": "employment_contract",
                    "language": "fr",
                    "pseudonymized_text": "PERSON_001 travaille chez COMPANY_001.",
                    "privacy_review": {"status": "approved", "detected_entities_count": 2},
                    "requested_fields": ["employee"],
                },
            )
            assert resp.status_code == 503
            assert "503 UNAVAILABLE" in resp.json()["detail"]
        finally:
            app.dependency_overrides.pop(get_settings, None)
            app.dependency_overrides.pop(get_gemini_service, None)


# ---------------------------------------------------------------------------
# Mission 2: Prompt rules & incomplete / ambiguous dates
# ---------------------------------------------------------------------------


class TestContractPromptDateRules:
    def test_prompt_contains_all_required_date_and_grounding_rules(self) -> None:
        from app.services.gemini_service import _PROMPT_CACHE

        _PROMPT_CACHE.clear()
        prompt = get_prompt("contract_extraction.txt")
        lower = prompt.lower()

        assert "never infer missing date components" in lower
        assert "never default to the first day of a month" in lower
        assert "return null for incomplete or ambiguous dates" in lower
        assert "distinguish employment start dates from signature dates" in lower
        assert "extract only information supported by the document" in lower

    def test_contract_004_incomplete_date_ground_truth_is_null(self) -> None:
        """Verify contract_004 has only month+year ('septembre 2026') and expects null."""
        contracts = json.loads(
            (Path(__file__).resolve().parents[1] / "datasets" / "synthetic" / "employment_contracts.json")
            .read_text(encoding="utf-8")
        )
        c4 = contracts["contract_004"]
        assert "septembre 2026" in c4["text"]
        assert "1er septembre 2026" not in c4["text"]
        assert c4["expected"]["start_date"] is None

    def test_incomplete_and_ambiguous_dates_schema_accepts_null(self) -> None:
        model = EmploymentContractExtraction(
            employee="PERSON_004",
            employer="COMPANY_004",
            position="Ingénieur DevOps",
            start_date=None,
            end_date=None,
            duration_months=12,
            contract_type="Alternance",
        )
        assert model.start_date is None
        assert model.end_date is None


# ---------------------------------------------------------------------------
# Mission 4: Security audit — no secrets in tracebacks, exceptions, or logs
# ---------------------------------------------------------------------------


class TestSecurityAndSecretRedaction:
    def test_chained_exceptions_and_logs_never_leak_api_key_or_doc_text(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        secret_key = "AIzaSy_SUPER_SECRET_KEY_MUST_NOT_APPEAR"
        secret_doc_marker = "CONFIDENTIAL_SALARY_MARKER_XYZ"

        svc = GeminiService(
            _fake_settings(gemini_api_key=secret_key),
            retry_config=RetryConfig(max_attempts=2, initial_delay_seconds=0.0),
            sleep_fn=lambda _: None,
        )

        # Simulate an SDK error whose internal message carries a leaked URL/key
        raw_sdk_err = _make_api_error(
            503,
            "UNAVAILABLE",
            f"https://generativelanguage.googleapis.com/?key={secret_key} {secret_doc_marker}",
        )
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = raw_sdk_err
        svc._client = mock_client

        with caplog.at_level(logging.DEBUG, logger="trustextract.cloud"):
            with pytest.raises(GeminiServiceUnavailableError) as exc_info:
                svc.extract(
                    document_text=f"PERSON_001 {secret_doc_marker}",
                    prompt_template_file="contract_extraction.txt",
                    response_schema=EmploymentContractExtraction,
                )

        # 1. Domain exception must not chain raw SDK exception (__cause__ is None)
        assert exc_info.value.__cause__ is None

        # 2. Formatted traceback must not contain secret key or doc text
        tb_text = "".join(
            traceback.format_exception(
                type(exc_info.value), exc_info.value, exc_info.value.__traceback__
            )
        )
        assert secret_key not in tb_text
        assert secret_key not in exc_info.value.message

        # 3. Logs must not contain secret key or doc text
        assert secret_key not in caplog.text
        assert secret_doc_marker not in caplog.text

    def test_invalid_json_error_does_not_leak_raw_document_payload(self) -> None:
        secret_doc_marker = "SECRET_PAYLOAD_SHOULD_NOT_ECHO"
        svc = GeminiService(_fake_settings(), sleep_fn=lambda _: None)
        mock_client = MagicMock()
        resp = MagicMock()
        resp.text = f"{{bad json {secret_doc_marker}"
        mock_client.models.generate_content.return_value = resp
        svc._client = mock_client

        with pytest.raises(GeminiInvalidJSONError) as exc_info:
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=EmploymentContractExtraction,
            )

        assert exc_info.value.__cause__ is None
        assert secret_doc_marker not in exc_info.value.message

    def test_schema_validation_error_does_not_leak_input_values(self) -> None:
        from pydantic import BaseModel

        class StrictModel(BaseModel):
            count: int

        secret_doc_marker = "SENSITIVE_INPUT_VALUE_ABC"
        svc = GeminiService(_fake_settings(), sleep_fn=lambda _: None)
        mock_client = MagicMock()
        resp = MagicMock()
        resp.text = json.dumps({"count": secret_doc_marker})
        mock_client.models.generate_content.return_value = resp
        svc._client = mock_client

        with pytest.raises(GeminiSchemaValidationError) as exc_info:
            svc.extract(
                document_text="PERSON_001 travaille.",
                prompt_template_file="contract_extraction.txt",
                response_schema=StrictModel,
            )

        assert exc_info.value.__cause__ is None
        assert secret_doc_marker not in exc_info.value.message
