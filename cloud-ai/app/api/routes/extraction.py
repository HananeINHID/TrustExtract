"""FastAPI extraction routes — Phase 3.2 (local V1 + legacy internal).

V1 endpoint (local, strict contract)
----------------------------------------
POST /api/v1/extract
  Accepts :class:`~app.schemas.request.V1ExtractionRequest` (5 fields,
  extra='forbid').  Rejects original_text, mapping, entities, etc.
  Sends only the anonymized_text to Gemini.

Legacy endpoint  (internal, backward compatibility)
----------------------------------------------------
POST /api/v1/extract/legacy
  Accepts the Phase-2 :class:`~app.schemas.request.ExtractionRequest`
  (privacy_review, requested_fields, pseudonymized_text).
  Preserved for existing integration tests and historical benchmarks.
  Not part of the V1 public contract.

Error mapping
-------------
All TrustExtractError subclasses are handled by the global exception handler
in app.main.  Unexpected errors propagate as 500.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from ipaddress import ip_address
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import Settings, get_settings
from app.pipelines.extraction import (
    UnsupportedDocumentTypeError,
    run_extraction,
)
from app.pipelines.validation import ValidationResult, validate_extraction_output
from app.schemas.request import ExtractionRequest, V1ExtractionRequest
from app.schemas.response import ExtractionResponse
from app.services.gemini_rate_limit import GeminiRateLimiter
from app.services.gemini_service import GeminiService
from app.utils.exceptions import GeminiNotConfiguredError, PrivacyReviewRequiredError

logger = logging.getLogger("trustextract.cloud")
_limiter_lock = Lock()


def _loopback(host: str | None) -> bool:
    try:
        address = ip_address(host)
    except ValueError:
        return False
    return address.is_loopback


async def require_local_http(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Keep standalone Gemini routes local until a public access policy is agreed."""
    if not settings.local_http_gemini_enabled:
        raise HTTPException(status_code=404, detail="Standalone Gemini HTTP endpoints are disabled.")
    try:
        host = request.url.hostname
    except ValueError:
        host = None
    if (
        request.client is None
        or not _loopback(request.client.host)
        or (host != "localhost" and not _loopback(host))
        or any(name == "forwarded" or name.startswith("x-forwarded-") for name in request.headers)
        or ("origin" in request.headers and request.headers["origin"] not in settings.allowed_origins)
    ):
        raise HTTPException(status_code=403, detail="Standalone Gemini HTTP endpoints require a direct loopback connection.")


router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_local_http)])


@lru_cache(maxsize=None)
def _http_rate_limiter(requests_per_minute: int) -> GeminiRateLimiter:
    return GeminiRateLimiter(requests_per_minute)


def get_gemini_service(settings: Settings = Depends(get_settings)) -> GeminiService:
    # lru_cache alone can construct two objects on concurrent first access.
    with _limiter_lock:
        limiter = _http_rate_limiter(settings.gemini_http_requests_per_minute)
    return GeminiService(settings, rate_limiter=limiter)


def _integrity_warnings(validation: ValidationResult) -> list[str]:
    if validation.has_violations:
        logger.warning("Pseudonym integrity check failed (violation_count=%d).", len(validation.violations))
    return validation.warnings + [
        f"Pseudonym integrity violation: {violation}" for violation in validation.violations
    ]


@router.get("/models", tags=["gemini"])
def list_models(
    settings: Settings = Depends(get_settings),
    gemini: GeminiService = Depends(get_gemini_service),
) -> dict:
    if not settings.gemini_configured:
        raise GeminiNotConfiguredError()
    return {"models": gemini.list_models()}


# ---------------------------------------------------------------------------
# V1 local endpoint (strict — Mission 3)
# ---------------------------------------------------------------------------


@router.post("/extract", response_model=ExtractionResponse, tags=["extraction"])
def extract_v1(
    payload: V1ExtractionRequest,
    settings: Settings = Depends(get_settings),
    gemini: GeminiService = Depends(get_gemini_service),
) -> ExtractionResponse:
    """V1 public extraction endpoint.

    Accepts only the five approved V1 fields.  Unknown fields (original_text,
    mapping, entities, privacy_mask, etc.) are rejected by Pydantic before
    this handler runs.

    Privacy gate
    ------------
    User approval and privacy preview are local responsibilities.  This
    endpoint trusts that the caller has completed them.  Schema validation
    here does not prove absence of sensitive data in anonymized_text.
    """
    # 1. Configuration gate
    if not settings.gemini_configured:
        raise GeminiNotConfiguredError()

    # 2. Run extraction pipeline
    # Only anonymized_text is sent to Gemini — no mapping, no original text.
    try:
        pipeline_result = run_extraction(
            document_id=payload.document_id,
            document_type=payload.document_type,
            pseudonymized_text=payload.anonymized_text,
            gemini_service=gemini,
        )
    except UnsupportedDocumentTypeError:
        raise HTTPException(status_code=422, detail="Unsupported document type.") from None

    # 3. Validate placeholder integrity
    validation = validate_extraction_output(
        pipeline_result.to_dict(),
        payload.anonymized_text,
    )

    warnings = _integrity_warnings(validation)

    status = "partial" if validation.has_violations else "success"

    return ExtractionResponse(
        document_id=payload.document_id,
        status=status,
        document_type=payload.document_type,
        extracted_fields=pipeline_result.to_dict(),
        warnings=warnings,
        inference_source="academic_gemini_api",
    )


# ---------------------------------------------------------------------------
# Legacy endpoint (backward compatibility — internal use only)
# ---------------------------------------------------------------------------


@router.post("/extract/legacy", response_model=ExtractionResponse, tags=["extraction"])
def extract_legacy(
    payload: ExtractionRequest,
    settings: Settings = Depends(get_settings),
    gemini: GeminiService = Depends(get_gemini_service),
) -> ExtractionResponse:
    """Legacy internal endpoint (Phase 2 contract).

    Retained for existing integration tests and historical benchmarks in
    development/testing only.  Disabled when app_env='production'.
    Not part of the V1 API.  New integrations must use POST /api/v1/extract.
    """
    if not settings.legacy_endpoint_enabled:
        raise HTTPException(
            status_code=404,
            detail="Legacy endpoint is disabled in this environment. Use POST /api/v1/extract.",
        )

    # 1. Privacy gate (legacy requires explicit approval)
    if payload.privacy_review.status != "approved":
        raise PrivacyReviewRequiredError()

    # 2. Configuration gate
    if not settings.gemini_configured:
        raise GeminiNotConfiguredError()

    # 3. Run extraction pipeline
    try:
        pipeline_result = run_extraction(
            document_id=payload.document_id,
            document_type=payload.document_type,
            pseudonymized_text=payload.pseudonymized_text,
            gemini_service=gemini,
        )
    except UnsupportedDocumentTypeError:
        raise HTTPException(status_code=422, detail="Unsupported document type.") from None

    # 4. Validate pseudonym integrity
    validation = validate_extraction_output(
        pipeline_result.to_dict(),
        payload.pseudonymized_text,
    )

    warnings = _integrity_warnings(validation)

    # 5. Filter to requested fields
    full_data = pipeline_result.to_dict()
    if payload.requested_fields:
        extracted_fields = {
            k: full_data.get(k)
            for k in payload.requested_fields
            if k in full_data
        }
    else:
        extracted_fields = full_data

    status = "partial" if validation.has_violations else "success"

    return ExtractionResponse(
        document_id=payload.document_id,
        status=status,
        document_type=payload.document_type,
        extracted_fields=extracted_fields,
        warnings=warnings,
        inference_source="academic_gemini_api",
    )
