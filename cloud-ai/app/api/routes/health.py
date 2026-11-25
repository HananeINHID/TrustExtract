from fastapi import APIRouter

from app import __version__
from app.config import get_settings
from app.schemas.response import HealthResponse

router = APIRouter()


@router.get("/", tags=["meta"])
def root() -> dict[str, str]:
    return {
        "name": "TrustExtract Cloud AI API",
        "version": __version__,
        "docs": "/docs",
    }


@router.get("/health", response_model=HealthResponse, tags=["meta"])
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="TrustExtract Cloud AI API",
        version=__version__,
        gemini_configured=settings.gemini_configured,
    )
