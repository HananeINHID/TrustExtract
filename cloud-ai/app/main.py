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
from app.utils.exceptions import TrustExtractError

logging.basicConfig(level=logging.INFO)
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
async def redact_logs(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    logger.info("%s %s", request.method, request.url.path)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return HTTP 422 without echoing raw input values or logging payloads."""
    sanitized_errors = [
        {
            "type": err.get("type", "validation_error"),
            "loc": list(err.get("loc", ())),
            "msg": str(err.get("msg", "Invalid input")),
        }
        for err in exc.errors()
    ]
    logger.warning(
        "Request validation failed (%d error(s)) at locations: %s",
        len(sanitized_errors),
        [e["loc"] for e in sanitized_errors],
    )
    return JSONResponse(status_code=422, content={"detail": sanitized_errors})


@app.exception_handler(TrustExtractError)
async def handle_domain_error(_request: Request, exc: TrustExtractError) -> JSONResponse:
    """Handle all TrustExtractError subclasses uniformly.

    The message field is safe to expose: it never contains API keys or secrets.
    The HTTP status code is set by the exception class.
    """
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(NotImplementedError)
async def handle_not_implemented(_request: Request, exc: NotImplementedError) -> JSONResponse:
    return JSONResponse(status_code=501, content={"detail": str(exc)})
