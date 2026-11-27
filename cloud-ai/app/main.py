import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.responses import Response

from app import __version__
from app.api.routes.extraction import router as extraction_router
from app.api.routes.health import router as health_router
from app.config import get_settings
from app.schemas.request import ExtractionRequest, PrivacyReview, V1ExtractionRequest
from app.utils.exceptions import TrustExtractError

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("trustextract.cloud")

settings = get_settings()

app = FastAPI(
    title="TrustExtract Cloud AI API",
    version=__version__,
    description=(
        "Academic remote extraction service. Accepts only user-approved "
        "pseudonymized text. Does not receive correspondence tables."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(health_router)
app.include_router(extraction_router)


@app.middleware("http")
async def handle_unexpected_errors(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        return await call_next(request)
    except Exception:
        # Keep body content and arbitrary exception messages out of server tracebacks.
        logger.error("INTERNAL_ERROR: Request failed unexpectedly.")
        return JSONResponse(status_code=500, content={"detail": "Internal service error."})


_VALIDATION_FIELDS = {
    "body", "query", "path", "header",
    *ExtractionRequest.model_fields, *PrivacyReview.model_fields, *V1ExtractionRequest.model_fields,
}


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Expose validation categories and known schema fields only."""
    sanitized_errors = [
        {
            "type": err.get("type", "validation_error"),
            "loc": [
                part if isinstance(part, str) and part in _VALIDATION_FIELDS else "[redacted]"
                for part in err.get("loc", ())
            ],
            "msg": "Invalid request field.",
        }
        for err in exc.errors()
    ]
    logger.warning("REQUEST_VALIDATION_ERROR (error_count=%d).", len(sanitized_errors))
    return JSONResponse(status_code=422, content={"detail": sanitized_errors})


@app.exception_handler(TrustExtractError)
async def handle_domain_error(_request: Request, exc: TrustExtractError) -> JSONResponse:
    """Handle all TrustExtractError subclasses uniformly.

    The message field is safe to expose: it never contains API keys or secrets.
    The HTTP status code is set by the exception class.
    """
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(NotImplementedError)
async def handle_not_implemented(_request: Request, _exc: NotImplementedError) -> JSONResponse:
    return JSONResponse(status_code=501, content={"detail": "Operation not implemented."})
