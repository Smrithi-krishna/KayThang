
import logging

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import router
from app.config import get_frontend_origins, is_production
from app.publication_routes import router as publication_router
from app.qr_routes import router as qr_router

logger = logging.getLogger(__name__)


def _set_security_headers(response: Response) -> Response:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()",
    )
    if is_production():
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


app = FastAPI(
    title="Kaithangu API",
    description="MVD Digital Notice Board",
    version="1.0.0",
    debug=False,
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    return _set_security_headers(response)


@app.exception_handler(Exception)
async def handle_unexpected_error(_request: Request, error: Exception):
    logger.error(
        "Unhandled API error.",
        exc_info=(type(error), error, error.__traceback__),
    )
    return _set_security_headers(
        JSONResponse(
            status_code=500,
            content={"detail": "An unexpected server error occurred."},
        ),
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_frontend_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(router)
app.include_router(publication_router)
app.include_router(qr_router)
