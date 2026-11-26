"""FastAPI extraction routes — Phase 3.2 (V1 public + legacy internal).

V1 endpoint  (public, strict contract)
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

from fastapi import APIRouter, Depends, HTTPException

from app.config import Settings, get_settings
from app.pipelines.extraction import (
    UnsupportedDocumentTypeError,
    run_extraction,
)
from app.pipelines.validation import validate_extraction_output
from app.schemas.request import ExtractionRequest, V1ExtractionRequest
from app.schemas.response import ExtractionResponse
from app.services.gemini_service import GeminiService
from app.utils.exceptions import GeminiNotConfiguredError, PrivacyReviewRequiredError

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger("trustextract.cloud")


def get_gemini_service(settings: Settings = Depends(get_settings)) -> GeminiService:
    return GeminiService(settings)


@router.get("/models", tags=["gemini"])
def list_models(
    settings: Settings = Depends(get_settings),
    gemini: GeminiService = Depends(get_gemini_service),
) -> dict:
    if not settings.gemini_configured:
        raise GeminiNotConfiguredError()
    return {"models": gemini.list_models()}


# ---------------------------------------------------------------------------
# V1 public endpoint (strict — Mission 3)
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
    except UnsupportedDocumentTypeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # 3. Validate placeholder integrity
    validation = validate_extraction_output(
        pipeline_result.to_dict(),
        payload.anonymized_text,
    )

    warnings = list(validation.warnings)
    if validation.has_violations:
        warnings.extend(
            [f"Pseudonym integrity violation: {v}" for v in validation.violations]
        )
        logger.warning(
            "Pseudonym violations in doc_id=%s: %s",
            payload.document_id,
            validation.violations,
        )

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
    Not part of the V1 public API.  New integrations must use POST /api/v1/extract.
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
    except UnsupportedDocumentTypeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # 4. Validate pseudonym integrity
    validation = validate_extraction_output(
        pipeline_result.to_dict(),
        payload.pseudonymized_text,
    )

    warnings = list(validation.warnings)
    if validation.has_violations:
        warnings.extend(
            [f"Pseudonym integrity violation: {v}" for v in validation.violations]
        )
        logger.warning(
            "Pseudonym violations in doc_id=%s: %s",
            payload.document_id,
            validation.violations,
        )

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
