"""Expanded exception hierarchy for TrustExtract Cloud AI — Phase 2.2.

All errors are safe to serialize: they never expose API keys, internal paths,
raw SDK HTTP requests, or document contents.
"""

from __future__ import annotations


class TrustExtractError(Exception):
    """Base class for all domain errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        # Internal inference details. HTTP handlers serialize only the safe message.
        self.inference_attempts = 0
        self.inference_time_ms: float | None = None
        self.rate_limit_wait_ms = 0.0
        self.raw_model_text: str | None = None
        self.parsed_json: object = None


# ---------------------------------------------------------------------------
# Configuration / authentication / availability
# ---------------------------------------------------------------------------


class GeminiNotConfiguredError(TrustExtractError):
    def __init__(self) -> None:
        super().__init__(
            "Gemini is not configured. Set GEMINI_API_KEY and GEMINI_MODEL in cloud-ai/.env. "
            "Run python scripts/test_gemini_connection.py to list accessible models.",
            status_code=503,
        )


class GeminiAuthenticationError(TrustExtractError):
    """Raised when the Gemini API rejects the API key (HTTP 401 / 403)."""

    def __init__(self) -> None:
        super().__init__(
            "Gemini authentication failed. The configured API key may be invalid or expired. "
            "Check GEMINI_API_KEY in cloud-ai/.env (key not logged for security).",
            status_code=503,
        )


class GeminiServiceUnavailableError(TrustExtractError):
    """Raised when the Gemini API is temporarily unavailable (HTTP 503 UNAVAILABLE)."""

    def __init__(self, attempts: int | None = None) -> None:
        detail = (
            f" after {attempts} attempt(s)" if attempts and attempts > 1 else ""
        )
        super().__init__(
            f"Gemini service is temporarily unavailable (503 UNAVAILABLE){detail}. "
            "This is a transient availability error, not an extraction quality failure. "
            "Please retry later.",
            status_code=503,
        )


# ---------------------------------------------------------------------------
# Quota / rate limiting
# ---------------------------------------------------------------------------


class GeminiQuotaExceededError(TrustExtractError):
    """Raised when the Gemini API returns a quota / rate-limit error (HTTP 429)."""

    def __init__(self) -> None:
        super().__init__(
            "Gemini API quota exceeded or rate limit reached. "
            "Wait before retrying or check your project quota at console.cloud.google.com.",
            status_code=429,
        )


class GeminiDailyQuotaExceededError(GeminiQuotaExceededError):
    """An explicit daily quota signal. Do not send further requests in this run."""

    def __init__(self) -> None:
        TrustExtractError.__init__(self, "Gemini daily request or token quota exhausted.", status_code=429)


# ---------------------------------------------------------------------------
# Response quality
# ---------------------------------------------------------------------------


class GeminiEmptyResponseError(TrustExtractError):
    """Raised when Gemini returns an empty text response."""

    def __init__(self) -> None:
        super().__init__(
            "Gemini returned an empty response. The document may be too short, "
            "the model may have refused to process it, or a transient error occurred.",
            status_code=502,
        )


class GeminiInvalidJSONError(TrustExtractError):
    """Raised when the Gemini response cannot be parsed as JSON."""

    def __init__(self, *, line: int | None = None, column: int | None = None) -> None:
        msg = "Gemini returned a response that is not valid JSON."
        if type(line) is int and type(column) is int:
            msg = f"{msg} Parse location: line {line}, column {column}."
        super().__init__(msg, status_code=502)


class GeminiSchemaValidationError(TrustExtractError):
    """Raised when the JSON response does not match the Pydantic schema."""

    def __init__(self, schema_name: str, *, error_count: int | None = None) -> None:
        names = {"EmploymentContractExtraction", "InvoiceExtraction", "CVExtraction"}
        schema = schema_name if schema_name in names else "structured extraction"
        msg = f"Gemini response does not match the expected schema '{schema}'."
        if type(error_count) is int:
            msg += f" Validation errors: {error_count}."
        super().__init__(msg, status_code=502)


# ---------------------------------------------------------------------------
# Timeout
# ---------------------------------------------------------------------------


class GeminiTimeoutError(TrustExtractError):
    """Raised when the Gemini request times out."""

    def __init__(self) -> None:
        super().__init__(
            "Gemini request timed out. The document may be too large or the API is slow. "
            "Retry later.",
            status_code=504,
        )


# ---------------------------------------------------------------------------
# Pseudonym integrity
# ---------------------------------------------------------------------------


class PseudonymIntegrityError(TrustExtractError):
    """Raised when the extraction result contains fabricated pseudonym tokens."""

    def __init__(self, violations: list[str]) -> None:
        self.violation_count = len(violations)
        super().__init__(
            f"Pseudonym integrity check failed ({self.violation_count} violations).",
            status_code=422,
        )


# ---------------------------------------------------------------------------
# Access control
# ---------------------------------------------------------------------------


class PrivacyReviewRequiredError(TrustExtractError):
    def __init__(self) -> None:
        super().__init__(
            "Remote extraction requires privacy_review.status=approved. "
            "This is a user decision, not proof that the text is free of sensitive data.",
            status_code=403,
        )
