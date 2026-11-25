from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    gemini_configured: bool


class ExtractionResponse(BaseModel):
    document_id: str
    status: Literal["success", "partial", "error"]
    document_type: str
    extracted_fields: dict[str, str | int | float | bool | None]
    warnings: list[str] = Field(default_factory=list)
    inference_source: Literal[
        "academic_gemini_api",
        "firebase_ai_on_device",
        "firebase_ai_in_cloud",
        "unavailable",
    ] | None = None
