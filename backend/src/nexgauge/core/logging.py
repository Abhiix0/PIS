"""Structured JSON logging.

Never logs `Authorization` headers, request bodies, tokens, emails, or
usernames. `request_id` and `user_id` (UUID only) come from context vars set by
the request-id middleware and the identity layer.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_var: ContextVar[str | None] = ContextVar("user_id", default=None)

# Header names that must never appear in logs.
_REDACTED_HEADERS = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-auth-token",
    }
)
_REDACT_VALUE = "[redacted]"
_REDACTED_HEADER_PATTERN = "|".join(
    sorted(map(re.escape, _REDACTED_HEADERS), key=len, reverse=True)
)
_REDACTION_PATTERN = re.compile(
    rf"(?im)(?P<header>\b(?:{_REDACTED_HEADER_PATTERN})\s*:\s*)[^\r\n]*"
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        rid = request_id_var.get()
        if rid:
            payload["request_id"] = rid
        uid = user_id_var.get()
        if uid:
            payload["user_id"] = uid
        # route/status/duration are passed as extras by middleware/call sites.
        for key in ("route", "http_status", "duration_ms", "event", "reason_code"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class RedactingFilter(logging.Filter):
    """Replaces any redacted header value found in the message with a placeholder."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        changed = _REDACTION_PATTERN.sub(
            lambda match: f"{match.group('header')}{_REDACT_VALUE}", msg
        )
        if changed != msg:
            record.msg = changed
            record.args = ()
        return True


def setup_logging(level: str = "INFO") -> None:
    """Configure root logging to emit JSON to stdout once."""
    root = logging.getLogger()
    if getattr(setup_logging, "_done", False):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RedactingFilter())
    root.handlers = [handler]
    root.setLevel(level)
    # Quiet noisy libs.
    for noisy in ("uvicorn.access", "uvicorn.error"):
        logging.getLogger(noisy).handlers = []
        logging.getLogger(noisy).propagate = True
    setup_logging._done = True  # type: ignore[attr-defined]
