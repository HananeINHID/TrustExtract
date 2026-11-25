from typing import Literal

from pydantic import BaseModel, Field


class PrivacyReview(BaseModel):
    status: Literal["approved", "rejected", "pending"]
    detected_entities_count: int = Field(ge=0)
    reviewed_at: str | None = None


class ExtractionRequest(BaseModel):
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
                    "pseudonymized_text": "PERSON_001 travaille chez COMPANY_001 depuis le 1 septembre 2026.",
                    "privacy_review": {
                        "status": "approved",
                        "detected_entities_count": 2,
                    },
                    "requested_fields": ["employee", "company", "start_date", "position"],
                }
            ]
        }
    }
