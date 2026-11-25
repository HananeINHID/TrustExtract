"""Reusable Gemini service for structured information extraction — Phase 2.1.

Changes from Phase 2
---------------------
- Full error handling: authentication, quota, timeout, empty response, invalid
  JSON, Pydantic schema validation failure.
- All error messages are safe (no API key, no model internals).
- Uses the expanded exception hierarchy from ``app.utils.exceptions``.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.config import Settings
from app.utils.exceptions import (
    GeminiAuthenticationError,
    GeminiEmptyResponseError,
    GeminiInvalidJSONError,
    GeminiNotConfiguredError,
    GeminiQuotaExceededError,
    GeminiSchemaValidationError,
    GeminiTimeoutError,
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


class GeminiExtractionResult:
    """Container returned by :meth:`GeminiService.extract`."""

    def __init__(
        self,
        *,
        data: "BaseModel",
        inference_time_ms: float,
        raw_json: str,
    ) -> None:
        self.data = data
        self.inference_time_ms = inference_time_ms
        self.raw_json = raw_json

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"GeminiExtractionResult("
            f"type={type(self.data).__name__}, "
            f"inference_time_ms={self.inference_time_ms:.0f})"
        )


class GeminiService:
    """Thin wrapper around the Google Gen AI SDK.

    Responsibilities
    ----------------
    - Lazy client initialization (avoids import-time API key validation).
    - Structured extraction via ``generate_content`` with a Pydantic response schema.
    - Prompt template loading from the file system.
    - Inference time measurement.
    - Comprehensive error mapping (auth, quota, timeout, empty, JSON, schema).
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any = None  # google.genai.Client, typed as Any to avoid hard import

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

            self._client = genai.Client(api_key=self._settings.gemini_api_key)
            logger.info(
                "Gemini client initialized. Model: %s (key redacted).",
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
        """Extract structured information from *document_text*.

        Parameters
        ----------
        document_text:
            The pseudonymized document content (untrusted).
        prompt_template_file:
            Filename (not full path) of the prompt template in ``app/prompts/``.
            The template must contain ``{document_text}`` as the only placeholder.
        response_schema:
            A Pydantic model class used as the structured-output schema.

        Returns
        -------
        GeminiExtractionResult

        Raises
        ------
        GeminiNotConfiguredError
            API key or model not set.
        GeminiAuthenticationError
            API key rejected (HTTP 401/403).
        GeminiQuotaExceededError
            Quota or rate limit hit (HTTP 429).
        GeminiTimeoutError
            Request timed out.
        GeminiEmptyResponseError
            Gemini returned an empty text field.
        GeminiInvalidJSONError
            Response text is not valid JSON.
        GeminiSchemaValidationError
            JSON is valid but does not match the Pydantic schema.
        """
        from google.genai import types

        client = self._client_or_raise()

        template = get_prompt(prompt_template_file)
        prompt = template.format(document_text=document_text)

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        t0 = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=self._settings.gemini_model,
                contents=prompt,
                config=config,
            )
        except Exception as exc:
            inference_time_ms = (time.perf_counter() - t0) * 1000
            self._handle_genai_exception(exc, inference_time_ms)

        inference_time_ms = (time.perf_counter() - t0) * 1000

        # --- Empty response guard ---
        raw_json: str = getattr(response, "text", None) or ""
        if not raw_json.strip():
            raise GeminiEmptyResponseError()

        # --- JSON validity guard ---
        try:
            json.loads(raw_json)
        except (json.JSONDecodeError, ValueError) as exc:
            raise GeminiInvalidJSONError(str(exc)) from exc

        # --- Pydantic schema validation ---
        try:
            validated = response_schema.model_validate_json(raw_json)
        except Exception as exc:
            raise GeminiSchemaValidationError(response_schema.__name__, str(exc)) from exc

        logger.info(
            "Extraction completed: schema=%s inference_time=%.0fms response_len=%d",
            response_schema.__name__,
            inference_time_ms,
            len(raw_json),
        )

        return GeminiExtractionResult(
            data=validated,
            inference_time_ms=inference_time_ms,
            raw_json=raw_json,
        )

    # ------------------------------------------------------------------
    # Error mapping (private)
    # ------------------------------------------------------------------

    @staticmethod
    def _handle_genai_exception(exc: Exception, inference_time_ms: float) -> None:
        """Map google-genai exceptions to TrustExtract domain errors.

        Never logs or re-raises the original exception message if it may
        contain the API key.
        """
        exc_str = str(exc).lower()
        exc_type = type(exc).__name__

        logger.error(
            "Gemini API call failed after %.0fms: %s (details redacted for security).",
            inference_time_ms,
            exc_type,
        )

        # Authentication failure
        if any(code in exc_str for code in ("401", "403", "unauthenticated", "permission")):
            raise GeminiAuthenticationError() from exc

        # Quota / rate limit
        if any(code in exc_str for code in ("429", "quota", "rate limit", "resource exhausted")):
            raise GeminiQuotaExceededError() from exc

        # Timeout
        if any(keyword in exc_str for keyword in ("timeout", "deadline", "timed out")):
            raise GeminiTimeoutError() from exc

        # Fallback — re-raise as a generic 502 with no detail
        from app.utils.exceptions import TrustExtractError

        raise TrustExtractError(
            f"Gemini API call failed: {exc_type}. Check logs for details.",
            status_code=502,
        ) from exc
