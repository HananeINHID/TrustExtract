"""FastAPI extraction route — Phase 2.1 (error handling added).

Calls the extraction pipeline and the validation layer.
Requires privacy_review.status == "approved" before any Gemini call.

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
from app.schemas.request import ExtractionRequest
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


@router.post("/extract", response_model=ExtractionResponse, tags=["extraction"])
def extract(
    payload: ExtractionRequest,
    settings: Settings = Depends(get_settings),
    gemini: GeminiService = Depends(get_gemini_service),
) -> ExtractionResponse:
    # 1. Privacy gate
    if payload.privacy_review.status != "approved":
        raise PrivacyReviewRequiredError()

    # 2. Configuration gate
    if not settings.gemini_configured:
        raise GeminiNotConfiguredError()

    # 3. Run extraction pipeline
    # TrustExtractError subclasses (auth, quota, timeout, empty, JSON, schema)
    # bubble up to the global handler in app.main.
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

    # 5. Filter to requested fields (return all if requested_fields is empty)
    full_data = pipeline_result.to_dict()
    if payload.requested_fields:
        extracted_fields = {
            k: full_data.get(k)
            for k in payload.requested_fields
            if k in full_data
        }
    else:
        extracted_fields = full_data

    status = "success"
    if validation.has_violations:
        status = "partial"

    return ExtractionResponse(
        document_id=payload.document_id,
        status=status,
        document_type=payload.document_type,
        extracted_fields=extracted_fields,
        warnings=warnings,
        inference_source="academic_gemini_api",
    )
