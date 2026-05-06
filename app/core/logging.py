import json
import logging
from contextvars import ContextVar
from datetime import datetime, timezone

# ContextVar stores one value per async "task" (i.e. one value per request).
# Even if 100 requests run at the same time, each one sees its own request_id here —
# they never overwrite each other. We read this in JSONFormatter so every log line
# automatically includes the right request_id without us passing it around manually.
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

# The extra fields our app passes via logger.info("...", extra={...}).
# Listing them explicitly makes it obvious what can appear in a log line.
_EXTRA_FIELDS = (
    "event",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "session_id",
    "model",
    "latency_ms",
    "tokens_used",
    "environment",
    "log_level",
    "error",
)


class JSONFormatter(logging.Formatter):
    """
    Turns every log record into a single-line JSON string.

    Why JSON? Plain text like "INFO request done" is hard to filter.
    JSON lets you query by field — e.g. find all requests where status_code=500,
    or all LLM calls that took longer than 2 seconds.

    Example output:
      {"timestamp": "2024-01-15T10:23:01Z", "level": "INFO",
       "message": "request_end", "request_id": "a3f8-...",
       "status_code": 200, "duration_ms": 45.2}
    """

    def format(self, record: logging.LogRecord) -> str:
        # Start with the four fields every log line should have
        log_line = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }

        # Add any of our known extra fields if they were passed in the call
        for field in _EXTRA_FIELDS:
            if hasattr(record, field):
                log_line[field] = getattr(record, field)

        return json.dumps(log_line)


def setup_logging(log_level: str = "INFO") -> None:
    """
    Swap Python's default plain-text logging for our JSON formatter.

    Call this once at startup. After that, every logger.info() / logger.error()
    call anywhere in the app will automatically produce a JSON log line.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())

    root = logging.getLogger()
    root.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    root.handlers = [handler]  # Replace any default handlers

    # These libraries log a lot of internal detail we don't need. Silence them.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
