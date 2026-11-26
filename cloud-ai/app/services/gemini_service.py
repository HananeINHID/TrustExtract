"""Reusable Gemini service for structured information extraction — Phase 2.2.

Changes from Phase 2.1
-----------------------
- Bounded retry strategy with exponential backoff + jitter for transient errors
  (especially 503 UNAVAILABLE) and a global duration cap.
- Explicitly disables redundant SDK-level retries via ``HttpRetryOptions(attempts=1)``.
- Uses structured SDK exception attributes (``code``, ``status``) before any
  message fallback.
- Maps 503 / UNAVAILABLE to :class:`~app.utils.exceptions.GeminiServiceUnavailableError`.
- Sanitizes error chaining (``from None``), JSON/Pydantic error details, and logs
  so secrets and document content can never leak into tracebacks or logs.
"""

from __future__ import annotations

import json
import logging
import random
import time
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.config import Settings
from app.services.gemini_rate_limit import GeminiRateLimiter, is_daily_quota_error, retry_after_seconds
from app.utils.exceptions import (
    GeminiAuthenticationError,
    GeminiDailyQuotaExceededError,
    GeminiEmptyResponseError,
    GeminiInvalidJSONError,
    GeminiNotConfiguredError,
    GeminiQuotaExceededError,
    GeminiSchemaValidationError,
    GeminiServiceUnavailableError,
    GeminiTimeoutError,
    TrustExtractError,
)

if TYPE_CHECKING:
    from pydantic import BaseModel

logger = logging.getLogger("trustextract.cloud")

# Directory that holds .txt prompt templates.
_PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"


def _load_prompt(filename: str) -> str:
    """Load a prompt template from the prompts directory."""
    path = _PROMPTS_DIR / filename
    return path.read_text(encoding="utf-8")


# Cache templates after first load (they don't change at runtime).
_PROMPT_CACHE: dict[str, str] = {}


def get_prompt(filename: str) -> str:
    """Return a prompt template, using an in-process cache."""
    if filename not in _PROMPT_CACHE:
        _PROMPT_CACHE[filename] = _load_prompt(filename)
    return _PROMPT_CACHE[filename]


# ---------------------------------------------------------------------------
# Retry configuration & structured exception inspection
# ---------------------------------------------------------------------------

_PERMANENT_STATUS_CODES: frozenset[int] = frozenset({400, 401, 403, 404, 422})
_PERMANENT_STATUSES: frozenset[str] = frozenset(
    {
        "INVALID_ARGUMENT",
        "UNAUTHENTICATED",
        "PERMISSION_DENIED",
        "NOT_FOUND",
        "FAILED_PRECONDITION",
    }
)
_DEFAULT_RETRYABLE_STATUS_CODES: tuple[int, ...] = (408, 429, 500, 502, 503, 504)
_DEFAULT_RETRYABLE_STATUSES: frozenset[str] = frozenset(
    {
        "UNAVAILABLE",
        "RESOURCE_EXHAUSTED",
        "DEADLINE_EXCEEDED",
        "INTERNAL",
        "ABORTED",
    }
)


@dataclass(frozen=True)
class RetryConfig:
    """Bounded exponential-backoff + jitter policy for transient Gemini errors."""

    max_attempts: int = 4
    initial_delay_seconds: float = 1.0
    max_delay_seconds: float = 8.0
    backoff_factor: float = 2.0
    jitter_ratio: float = 0.25
    max_total_duration_seconds: float = 20.0
    retryable_status_codes: tuple[int, ...] = _DEFAULT_RETRYABLE_STATUS_CODES
    retryable_statuses: frozenset[str] = _DEFAULT_RETRYABLE_STATUSES

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.initial_delay_seconds < 0:
            raise ValueError("initial_delay_seconds must be >= 0")
        if self.max_delay_seconds < 0:
            raise ValueError("max_delay_seconds must be >= 0")
        if self.backoff_factor < 1.0:
            raise ValueError("backoff_factor must be >= 1.0")
        if not 0.0 <= self.jitter_ratio <= 1.0:
            raise ValueError("jitter_ratio must be in [0.0, 1.0]")
        if self.max_total_duration_seconds < 0:
            raise ValueError("max_total_duration_seconds must be >= 0")

    @classmethod
    def from_settings(cls, settings: Settings) -> "RetryConfig":
        """Build a RetryConfig from application Settings."""
        return cls(
            max_attempts=settings.gemini_retry_max_attempts,
            initial_delay_seconds=settings.gemini_retry_initial_delay_seconds,
            max_delay_seconds=settings.gemini_retry_max_delay_seconds,
            backoff_factor=settings.gemini_retry_backoff_factor,
            jitter_ratio=settings.gemini_retry_jitter_ratio,
            max_total_duration_seconds=settings.gemini_retry_max_total_duration_seconds,
        )

    def compute_delay(self, attempt_number: int, random_fn: Callable[[], float]) -> float:
        """Compute delay in seconds after failed *attempt_number* (1-based)."""
        base = min(
            self.max_delay_seconds,
            self.initial_delay_seconds * (self.backoff_factor ** (attempt_number - 1)),
        )
        if base <= 0:
            return 0.0
        jitter = base * self.jitter_ratio * max(0.0, min(1.0, random_fn()))
        return min(self.max_delay_seconds, base + jitter)


def _extract_structured_error_info(exc: Exception) -> tuple[int | None, str]:
    """Return ``(code, status)`` from structured SDK error attributes if present."""
    raw_code = getattr(exc, "code", None)
    code: int | None = raw_code if isinstance(raw_code, int) else None
    raw_status = getattr(exc, "status", None)
    status = raw_status.upper() if isinstance(raw_status, str) else ""
    return code, status


def _is_transient_transport_exception(exc: Exception) -> bool:
    """Detect Python/httpx network or timeout exceptions without reading messages."""
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    try:
        import httpx

        if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
            return True
    except ImportError:
        pass
    return False


def is_retryable_exception(exc: Exception, retry_config: RetryConfig) -> bool:
    """Return True only when *exc* represents a transient, retryable failure.

    Permanent errors (authentication, invalid argument, invalid JSON/schema,
    empty responses, unknown programming errors) ALWAYS return False.
    """
    if isinstance(
        exc,
        (
            GeminiNotConfiguredError,
            GeminiAuthenticationError,
            GeminiEmptyResponseError,
            GeminiInvalidJSONError,
            GeminiSchemaValidationError,
            ValueError,
            TypeError,
        ),
    ):
        return False

    code, status = _extract_structured_error_info(exc)

    # Structured permanent error check takes priority
    if code in _PERMANENT_STATUS_CODES or status in _PERMANENT_STATUSES:
        return False

    # Structured retryable error check
    if code in retry_config.retryable_status_codes or status in retry_config.retryable_statuses:
        return True

    # Native Python / httpx transport errors
    if _is_transient_transport_exception(exc):
        return True

    # Fallback ONLY when structured code/status are absent (e.g. generic mocks)
    if code is None and not status:
        exc_str = str(exc).lower()
        if any(p in exc_str for p in ("401", "403", "400", "404", "unauthenticated", "permission", "invalid_argument")):
            return False
        if any(
            t in exc_str
            for t in (
                "503",
                "unavailable",
                "429",
                "quota",
                "rate limit",
                "resource exhausted",
                "resource_exhausted",
                "timeout",
                "deadline",
                "timed out",
                "502",
                "504",
                "500",
            )
        ):
            return True

    return False


class GeminiExtractionResult:
    """Container returned by :meth:`GeminiService.extract`."""

    def __init__(
        self,
        *,
        data: "BaseModel",
        inference_time_ms: float,
        raw_json: str,
        attempts: int = 1,
        parsed_json: Any = None,
        rate_limit_wait_ms: float = 0.0,
    ) -> None:
        self.parsed_json = parsed_json
        self.rate_limit_wait_ms = rate_limit_wait_ms
        self.data = data
        self.inference_time_ms = inference_time_ms
        self.raw_json = raw_json
        self.attempts = attempts

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"GeminiExtractionResult("
            f"type={type(self.data).__name__}, "
            f"inference_time_ms={self.inference_time_ms:.0f}, "
            f"attempts={self.attempts})"
        )


class GeminiService:
    """Thin wrapper around the Google Gen AI SDK.

    Responsibilities
    ----------------
    - Lazy client initialization with SDK-level retries explicitly disabled
      so retry policy is non-redundant and centrally bounded.
    - Structured extraction via ``generate_content`` with a Pydantic response schema.
    - Bounded retry with exponential backoff, jitter, and global duration cap
      for transient errors (e.g. 503 UNAVAILABLE).
    - Prompt template loading from the file system.
    - Inference time measurement.
    - Safe, secret-free error mapping.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        retry_config: RetryConfig | None = None,
        sleep_fn: Callable[[float], None] | None = None,
        clock_fn: Callable[[], float] | None = None,
        random_fn: Callable[[], float] | None = None,
        rate_limiter: GeminiRateLimiter | None = None,
    ) -> None:
        self._settings = settings
        self._client: Any = None  # google.genai.Client, typed as Any to avoid hard import
        self._retry_config = retry_config or RetryConfig.from_settings(settings)
        self._sleep_fn = sleep_fn or time.sleep
        self._clock_fn = clock_fn or time.monotonic
        self._random_fn = random_fn or random.random
        self._rate_limiter = rate_limiter

    # ------------------------------------------------------------------
    # Configuration helpers
    # ------------------------------------------------------------------

    def require_configured(self) -> None:
        """Raise :class:`GeminiNotConfiguredError` if the API is not ready."""
        if not self._settings.gemini_configured:
            raise GeminiNotConfiguredError()

    def _client_or_raise(self) -> Any:
        """Return (or lazily create) the ``genai.Client``, or raise."""
        self.require_configured()
        if self._client is None:
            from google import genai
            from google.genai import types

            # Disable SDK-level retries so GeminiService owns the bounded retry
            # loop and avoids redundant/stacked retries.
            http_options = types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=1),
                timeout=self._settings.gemini_request_timeout_ms,
            )
            self._client = genai.Client(
                api_key=self._settings.gemini_api_key,
                http_options=http_options,
            )
            logger.info(
                "Gemini client initialized. Model: %s (key redacted, sdk_retries=disabled).",
                self._settings.gemini_model,
            )
        return self._client

    # ------------------------------------------------------------------
    # Model listing (retained from phase 1)
    # ------------------------------------------------------------------

    def list_models(self) -> list[dict[str, str]]:
        """Return up to 50 accessible model names and display names."""
        client = self._client_or_raise()
        models: list[dict[str, str]] = []
        for model in client.models.list():
            name = getattr(model, "name", "") or ""
            display = getattr(model, "display_name", "") or name
            models.append({"name": name, "display_name": display})
            if len(models) >= 50:
                break
        logger.info("Listed %s Gemini models (names only, no secrets).", len(models))
        return models

    # ------------------------------------------------------------------
    # Structured extraction
    # ------------------------------------------------------------------

    def extract(
        self,
        *,
        document_text: str,
        prompt_template_file: str,
        response_schema: type["BaseModel"],
    ) -> GeminiExtractionResult:
        """Extract structured information from *document_text* with bounded retries."""
        from google.genai import types

        client = self._client_or_raise()

        template = get_prompt(prompt_template_file)
        prompt = template.format(document_text=document_text)

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        rc = self._retry_config
        start_time = self._clock_fn()
        pacing_seconds = 0.0

        def inference_elapsed() -> float:
            return max(0.0, self._clock_fn() - start_time - pacing_seconds)

        def record_failure(
            error: TrustExtractError, elapsed_ms: float, *,
            raw_text: str | None = None, parsed_json: Any = None,
        ) -> TrustExtractError:
            error.inference_attempts = attempts_made
            error.inference_time_ms = elapsed_ms
            error.rate_limit_wait_ms = pacing_seconds * 1000
            error.raw_model_text = raw_text
            error.parsed_json = parsed_json
            return error

        def raise_mapped_error(exc: Exception, elapsed_ms: float) -> None:
            try:
                self._handle_genai_exception(exc, elapsed_ms, attempts=attempts_made)
            except TrustExtractError as error:
                raise record_failure(error, elapsed_ms) from None

        response: Any = None
        attempts_made = 0

        for attempt in range(1, rc.max_attempts + 1):
            limiter = self._rate_limiter
            retry_after = None
            slot = limiter.request_slot() if limiter else nullcontext(0.0)
            try:
                with slot as paced_wait:
                    pacing_seconds += paced_wait
                    attempts_made = attempt
                    try:
                        response = client.models.generate_content(
                            model=self._settings.gemini_model,
                            contents=prompt,
                            config=config,
                        )
                    except Exception as exc:
                        code, status = _extract_structured_error_info(exc)
                        if code == 429 or status == "RESOURCE_EXHAUSTED":
                            if is_daily_quota_error(exc):
                                if limiter:
                                    limiter.stop_for_daily_quota()
                                raise GeminiDailyQuotaExceededError() from None
                            retry_after = retry_after_seconds(exc)
                            if limiter and retry_after is not None:
                                limiter.defer(retry_after)
                        raise
                break
            except GeminiDailyQuotaExceededError as exc:
                raise record_failure(exc, inference_elapsed() * 1000) from None
            except Exception as exc:
                elapsed_ms = inference_elapsed() * 1000
                retryable = is_retryable_exception(exc, rc)
                code, status = _extract_structured_error_info(exc)

                if not retryable or attempt >= rc.max_attempts:
                    raise_mapped_error(exc, elapsed_ms)

                delay = rc.compute_delay(attempt, self._random_fn)
                if not limiter and retry_after is not None:
                    delay = max(delay, retry_after)
                remaining = rc.max_total_duration_seconds - inference_elapsed()

                if remaining <= 0 or delay > remaining:
                    logger.warning(
                        "Gemini retry budget exhausted before attempt %d/%d "
                        "(elapsed=%.0fms, next_delay=%.2fs, remaining=%.2fs, code=%s, status=%s).",
                        attempt + 1,
                        rc.max_attempts,
                        elapsed_ms,
                        delay,
                        max(0.0, remaining),
                        code,
                        status or "none",
                    )
                    raise_mapped_error(exc, elapsed_ms)

                logger.warning(
                    "Transient Gemini failure on attempt %d/%d (type=%s, code=%s, status=%s). "
                    "Retrying in %.2fs.",
                    attempt,
                    rc.max_attempts,
                    type(exc).__name__,
                    code,
                    status or "none",
                    delay,
                )
                if delay > 0:
                    self._sleep_fn(delay)

        inference_time_ms = inference_elapsed() * 1000

        # --- Empty response guard (never retried) ---
        raw_json: str | None = getattr(response, "text", None)
        if raw_json is None or not raw_json.strip():
            raise record_failure(GeminiEmptyResponseError(), inference_time_ms, raw_text=raw_json)

        # --- JSON validity guard (never retried; detail sanitized) ---
        try:
            parsed_json = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            safe_detail = f"{exc.msg} (line {exc.lineno}, col {exc.colno})"
            raise record_failure(GeminiInvalidJSONError(safe_detail), inference_time_ms, raw_text=raw_json) from None
        except ValueError:
            raise record_failure(
                GeminiInvalidJSONError("malformed JSON payload"), inference_time_ms, raw_text=raw_json
            ) from None

        # --- Pydantic schema validation (never retried; detail sanitized) ---
        try:
            validated = response_schema.model_validate_json(raw_json)
        except Exception as exc:
            safe_detail = self._sanitize_validation_error(exc)
            raise record_failure(
                GeminiSchemaValidationError(response_schema.__name__, safe_detail),
                inference_time_ms, raw_text=raw_json, parsed_json=parsed_json,
            ) from None

        logger.info(
            "Extraction completed: schema=%s inference_time=%.0fms attempts=%d response_len=%d",
            response_schema.__name__,
            inference_time_ms,
            attempts_made,
            len(raw_json),
        )

        return GeminiExtractionResult(
            data=validated,
            inference_time_ms=inference_time_ms,
            raw_json=raw_json,
            attempts=attempts_made,
            parsed_json=parsed_json,
            rate_limit_wait_ms=pacing_seconds * 1000,
        )

    # ------------------------------------------------------------------
    # Error sanitization & mapping (private)
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_validation_error(exc: Exception) -> str:
        """Extract field locations and error types without echoing document values."""
        errors_fn = getattr(exc, "errors", None)
        if callable(errors_fn):
            try:
                errs = errors_fn(include_url=False, include_input=False)
                parts = [
                    f"{'.'.join(str(p) for p in e.get('loc', ()))}: {e.get('type', 'invalid')}"
                    for e in errs[:5]
                ]
                return "; ".join(parts) if parts else "schema validation failed"
            except Exception:
                pass
        return type(exc).__name__

    @staticmethod
    def _handle_genai_exception(
        exc: Exception,
        inference_time_ms: float,
        *,
        attempts: int = 1,
    ) -> None:
        """Map SDK / transport exceptions to safe domain errors.

        Security notes:
        - Uses structured ``code`` and ``status`` attributes first.
        - Never logs raw ``str(exc)`` (which could contain URLs or headers).
        - Uses ``from None`` when raising so raw SDK/httpx exception objects are
          not chained into tracebacks.
        """
        code, status = _extract_structured_error_info(exc)
        exc_type = type(exc).__name__

        logger.error(
            "Gemini API call failed after %.0fms (%d attempt(s)): type=%s code=%s status=%s "
            "(raw details redacted for security).",
            inference_time_ms,
            attempts,
            exc_type,
            code,
            status or "none",
        )

        # 1. Structured attributes (preferred)
        if code in (401, 403) or status in ("UNAUTHENTICATED", "PERMISSION_DENIED"):
            raise GeminiAuthenticationError() from None

        if code == 429 or status == "RESOURCE_EXHAUSTED":
            raise GeminiQuotaExceededError() from None

        if code == 503 or status == "UNAVAILABLE":
            raise GeminiServiceUnavailableError(attempts=attempts) from None

        if code in (408, 504) or status == "DEADLINE_EXCEEDED" or _is_transient_transport_exception(exc):
            if isinstance(exc, ConnectionError):
                raise GeminiServiceUnavailableError(attempts=attempts) from None
            raise GeminiTimeoutError() from None

        if code in (400, 404) or status in ("INVALID_ARGUMENT", "NOT_FOUND", "FAILED_PRECONDITION"):
            raise TrustExtractError(
                f"Gemini API rejected the request (code={code or 'unknown'}, status={status or 'invalid'}).",
                status_code=400,
            ) from None

        # 2. Message fallback ONLY when structured attributes were unavailable
        if code is None and not status:
            exc_str = str(exc).lower()
            if any(k in exc_str for k in ("401", "403", "unauthenticated", "permission")):
                raise GeminiAuthenticationError() from None
            if any(k in exc_str for k in ("429", "quota", "rate limit", "resource exhausted", "resource_exhausted")):
                raise GeminiQuotaExceededError() from None
            if "503" in exc_str or "unavailable" in exc_str:
                raise GeminiServiceUnavailableError(attempts=attempts) from None
            if any(k in exc_str for k in ("timeout", "deadline", "timed out")):
                raise GeminiTimeoutError() from None

        # 3. Safe generic fallback
        raise TrustExtractError(
            f"Gemini API call failed ({exc_type}, code={code or 'unknown'}).",
            status_code=502,
        ) from None
