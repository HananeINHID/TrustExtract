"""Information extraction pipeline.

Orchestrates the full extraction flow for a pseudonymized document:
  1. Select the appropriate Pydantic schema and prompt template for the document type.
  2. Call :class:`~app.services.gemini_service.GeminiService` for structured extraction.
  3. Return a typed result with metadata (inference time, warnings, source).

Supported document types (Phase 2)
------------------------------------
- ``employment_contract``  — fully implemented.
- ``invoice``              — schema + prompt ready; wired into the pipeline.
- ``cv``                   — schema + prompt ready; wired into the pipeline.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.schemas.documents import (
    CVExtraction,
    EmploymentContractExtraction,
    InvoiceExtraction,
)
from app.services.gemini_service import GeminiExtractionResult, GeminiService

logger = logging.getLogger("trustextract.cloud")

# Map document_type → (Pydantic schema class, prompt template filename)
_DOCUMENT_TYPE_REGISTRY: dict[str, tuple[type[BaseModel], str]] = {
    "employment_contract": (EmploymentContractExtraction, "contract_extraction.txt"),
    "invoice": (InvoiceExtraction, "invoice_extraction.txt"),
    "cv": (CVExtraction, "cv_extraction.txt"),
}

SUPPORTED_DOCUMENT_TYPES: frozenset[str] = frozenset(_DOCUMENT_TYPE_REGISTRY.keys())


@dataclass
class ExtractionPipelineResult:
    """Result of the extraction pipeline for a single document."""

    document_id: str
    document_type: str
    extracted_data: BaseModel
    inference_time_ms: float
    raw_json: str
    warnings: list[str] = field(default_factory=list)
    inference_source: str = "academic_gemini_api"
    attempts: int = 1
    parsed_json: Any = None
    rate_limit_wait_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Return the extracted data as a plain dictionary (nulls included)."""
        return self.extracted_data.model_dump()


class UnsupportedDocumentTypeError(ValueError):
    """Raised when the requested document_type has no registered handler."""

    def __init__(self, document_type: str) -> None:
        supported = ", ".join(sorted(SUPPORTED_DOCUMENT_TYPES))
        super().__init__(
            f"Unsupported document type: '{document_type}'. "
            f"Supported types: {supported}."
        )
        self.document_type = document_type


def run_extraction(
    *,
    document_id: str,
    document_type: str,
    pseudonymized_text: str,
    gemini_service: GeminiService,
) -> ExtractionPipelineResult:
    """Extract structured fields from a pseudonymized document.

    Parameters
    ----------
    document_id:
        Opaque document identifier (for traceability only; not used by the model).
    document_type:
        One of the supported document types (see :data:`SUPPORTED_DOCUMENT_TYPES`).
    pseudonymized_text:
        The full text of the pseudonymized document.  Treated as untrusted data.
    gemini_service:
        A configured :class:`~app.services.gemini_service.GeminiService` instance.

    Returns
    -------
    ExtractionPipelineResult
    """
    if document_type not in _DOCUMENT_TYPE_REGISTRY:
        raise UnsupportedDocumentTypeError(document_type)

    schema_class, prompt_file = _DOCUMENT_TYPE_REGISTRY[document_type]

    logger.info(
        "Starting extraction: doc_id=%s type=%s schema=%s",
        document_id,
        document_type,
        schema_class.__name__,
    )

    result: GeminiExtractionResult = gemini_service.extract(
        document_text=pseudonymized_text,
        prompt_template_file=prompt_file,
        response_schema=schema_class,
    )

    return ExtractionPipelineResult(
        document_id=document_id,
        document_type=document_type,
        extracted_data=result.data,
        inference_time_ms=result.inference_time_ms,
        raw_json=result.raw_json,
        attempts=result.attempts,
        parsed_json=result.parsed_json,
        rate_limit_wait_ms=result.rate_limit_wait_ms,
    )
