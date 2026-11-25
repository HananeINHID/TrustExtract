"""Request schemas for TrustExtract Cloud AI — V1 public contract.

V1ExtractionRequest (public API, strict)
-----------------------------------------
Implements the approved V1 integration contract.  Exactly five fields are
accepted; any unknown field is rejected with HTTP 422.  The ``extra = "forbid"``
setting ensures that fields such as ``original_text``, ``mapping``, ``entities``,
``privacy_mask``, or ``source_text`` never reach the extraction pipeline.

ExtractionRequest (internal / legacy)
---------------------------------------
Retained for backward compatibility with existing internal Python functions,
integration tests, and historical benchmarks written against the Phase-2
interface.  It is **not** exposed as a public API endpoint.  New integrations
must use the V1 schema.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# V1 public request schema  (Mission 3)
# ---------------------------------------------------------------------------

SUPPORTED_DOCUMENT_TYPES_V1: frozenset[str] = frozenset(
    {"employment_contract", "invoice", "cv"}
)
SUPPORTED_LANGUAGES_V1: frozenset[str] = frozenset({"fr", "en"})


class V1ExtractionRequest(BaseModel):
    """Strict V1 cloud request schema.

    Implements the approved V1 integration contract.  Exactly five fields
    are accepted.  Unknown fields are rejected (extra='forbid').

    Forbidden fields (rejected with 422):
        original_text, source_text, original_values, mapping, entities,
        privacy_mask and any other undeclared field.

    Note
    ----
    Schema validation alone does not prove the absence of sensitive data
    inside ``anonymized_text``.  NER systems and manual review can miss
    entities; user approval and the privacy preview are local responsibilities.
    """

    model_config = {"extra": "forbid"}

    schema_version: Annotated[
        Literal["1.0"],
        Field(description="Contract version.  Must be '1.0'."),
    ]

    document_id: Annotated[
        str,
        Field(
            min_length=1,
            max_length=256,
            description=(
                "Opaque document identifier.  Used for traceability only.  "
                "Must not contain original personal values."
            ),
        ),
    ]

    document_type: Annotated[
        Literal["employment_contract", "invoice", "cv"],
        Field(description="Type of the document selected by the user."),
    ]

    language: Annotated[
        Literal["fr", "en"],
        Field(description="Document language selected by the user."),
    ]

    anonymized_text: Annotated[
        str,
        Field(
            min_length=1,
            max_length=200_000,
            description=(
                "Pseudonymized document text using V1 bracket placeholders "
                "(e.g. [GIVENNAME_1], [COMPANY_1]).  "
                "User-approved privacy preview has already been completed locally."
            ),
        ),
    ]

    @model_validator(mode="after")
    def _document_id_must_not_look_like_pii(self) -> "V1ExtractionRequest":
        """Warn if document_id looks like it may contain personal data.

        This is a best-effort heuristic only.  It does not guarantee absence
        of PII in the identifier.
        """
        # Basic check: common PII patterns in document IDs
        import re

        pii_patterns = [
            r"\b[A-Z][a-z]+ [A-Z][a-z]+\b",  # First Last
            r"\b\d{3}-\d{2}-\d{4}\b",          # SSN-like
            r"\b[\w.+-]+@[\w-]+\.\w+\b",        # email
        ]
        for pattern in pii_patterns:
            if re.search(pattern, self.document_id):
                raise ValueError(
                    f"document_id '{self.document_id[:40]}…' appears to contain "
                    "personal data.  Use an opaque identifier instead."
                )
        return self


# ---------------------------------------------------------------------------
# Internal / legacy request schema  (preserved for backward compatibility)
# ---------------------------------------------------------------------------


class PrivacyReview(BaseModel):
    status: Literal["approved", "rejected", "pending"]
    detected_entities_count: int = Field(ge=0)
    reviewed_at: str | None = None


class ExtractionRequest(BaseModel):
    """Internal request schema used by existing tests and the legacy endpoint.

    Not exposed as a V1 public API endpoint.  New integrations must use
    :class:`V1ExtractionRequest`.
    """

    document_id: str = Field(min_length=1)
    document_type: str = Field(min_length=1)
    language: str = Field(min_length=2)
    pseudonymized_text: str = Field(min_length=1)
    privacy_review: PrivacyReview
    requested_fields: list[str] = Field(min_length=1)

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "document_id": "doc_001",
                    "document_type": "employment_contract",
                    "language": "fr",
                    "pseudonymized_text": (
                        "[GIVENNAME_1] [SURNAME_1] travaille chez [COMPANY_1] "
                        "depuis le [DATE_1]."
                    ),
                    "privacy_review": {
                        "status": "approved",
                        "detected_entities_count": 4,
                    },
                    "requested_fields": ["employee", "company", "start_date", "position"],
                }
            ]
        }
    }
