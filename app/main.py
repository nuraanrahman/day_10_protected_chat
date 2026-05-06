import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.middleware import LoggingMiddleware, RequestIDMiddleware
from app.routers import chat
from app.routers.chat import limiter  # shared Limiter instance defined in chat.py

logger = logging.getLogger(__name__)


async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Return a friendly JSON 429 instead of slowapi's default plain-text response."""
    return JSONResponse(
        status_code=429,
        content={
            "error": "rate_limit_exceeded",
            "detail": "Too many requests. Max is 10 per minute. Please slow down.",
        },
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_level)
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")
    logger.info("startup", extra={
        "event": "startup",
        "environment": settings.environment,
        "model": settings.default_model,
    })
    yield
    logger.info("shutdown", extra={"event": "shutdown"})


app = FastAPI(title="Protected Chat API", lifespan=lifespan)

# slowapi reads the limiter from app.state.limiter — this line is required.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)

# Middleware runs in reverse order (last added = first to run).
# So RequestIDMiddleware runs first (sets the ID), then LoggingMiddleware reads it.
app.add_middleware(LoggingMiddleware)
app.add_middleware(RequestIDMiddleware)

app.include_router(chat.router)
