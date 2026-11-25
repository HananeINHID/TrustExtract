from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.schemas.request import ExtractionRequest
from app.schemas.response import ExtractionResponse
from app.services.gemini_service import GeminiService
from app.utils.exceptions import GeminiNotConfiguredError, PrivacyReviewRequiredError

router = APIRouter(prefix="/api/v1")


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
) -> ExtractionResponse:
    if payload.privacy_review.status != "approved":
        raise PrivacyReviewRequiredError()
    if not settings.gemini_configured:
        raise GeminiNotConfiguredError()
    raise NotImplementedError(
        "The extraction pipeline is intentionally not implemented in this initialization phase."
    )
