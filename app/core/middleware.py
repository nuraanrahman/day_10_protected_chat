import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import request_id_var

logger = logging.getLogger(__name__)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Give every request a unique ID before anything else runs.

    Why do we need a unique ID?
    When multiple users send requests at the same time, their log lines get mixed
    together in the terminal. A unique ID (like "a3f8c1d2-...") lets you filter
    all logs for a single request — critical for debugging production issues.

    We store the ID in request_id_var (a ContextVar defined in logging.py).
    The JSON formatter reads it automatically, so every log line produced during
    this request will carry the same request_id without any extra work.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Generate a new unique ID for this request
        request_id = str(uuid.uuid4())

        # Store it in the ContextVar so the rest of the app can read it
        request_id_var.set(request_id)

        # Hand off to the next layer (LoggingMiddleware → route handler)
        response = await call_next(request)

        # Echo the ID back in a response header so clients can reference it in bug reports
        response.headers["X-Request-ID"] = request_id
        return response


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Log every request with method, path, status code, and how long it took.
    Also adds an X-Process-Time header to the response.

    Two log lines are produced per request:
      1. request_start — logged immediately, before the route handler runs
      2. request_end   — logged after, includes the status code and duration_ms

    Example log lines (as JSON):
      {"event": "request_start", "method": "POST", "path": "/chat", ...}
      {"event": "request_end",   "method": "POST", "path": "/chat", "status_code": 200, "duration_ms": 123.4, ...}
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # --- Step 1: Log that a request has arrived ---
        logger.info("request_start", extra={
            "event": "request_start",
            "method": request.method,
            "path": request.url.path,
        })

        # --- Step 2: Start the clock, then run the actual route handler ---
        start = time.perf_counter()
        response = await call_next(request)

        # --- Step 3: Stop the clock and calculate how long it took ---
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        # --- Step 4: Log the outcome ---
        logger.info("request_end", extra={
            "event": "request_end",
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        })

        # --- Step 5: Attach timing to the response header for easy inspection ---
        response.headers["X-Process-Time"] = f"{duration_ms}ms"
        return response
