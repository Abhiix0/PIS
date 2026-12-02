"""Exception hierarchy and problem+json (RFC 9457) handling.

Every error response is `application/problem+json` with a stable machine `code`
and a `request_id`. Unexpected errors become `internal_error` with no internals.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException


class ProblemDetail(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    code: str
    request_id: str | None = None
    errors: list[dict[str, Any]] | None = None


class NexGaugeError(Exception):
    """Base class for expected, mapped errors."""

    status_code: int = 500
    code: str = "internal_error"
    title: str = "Internal error"

    def __init__(
        self,
        detail: str | None = None,
        *,
        errors: list[dict[str, Any]] | None = None,
    ) -> None:
        self.detail = detail
        self.errors = errors
        super().__init__(detail or self.title)


class NotFoundError(NexGaugeError):
    status_code = 404
    code = "not_found"
    title = "Not found"


class ForbiddenError(NexGaugeError):
    status_code = 403
    code = "forbidden"
    title = "Forbidden"


class ConflictError(NexGaugeError):
    status_code = 409
    code = "conflict"
    title = "Conflict"


class ValidationError(NexGaugeError):
    status_code = 422
    code = "validation_failed"
    title = "Validation failed"


class RateLimitError(NexGaugeError):
    status_code = 429
    code = "rate_limited"
    title = "Rate limited"

    def __init__(self, detail: str | None = None, *, retry_after: int | None = None) -> None:
        super().__init__(detail)
        self.retry_after = retry_after


class RequestTooLargeError(NexGaugeError):
    status_code = 413
    code = "request_too_large"
    title = "Request too large"


class UpstreamUnavailableError(NexGaugeError):
    status_code = 502
    code = "upstream_unavailable"
    title = "Upstream unavailable"


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _problem_response(
    request: Request,
    status: int,
    code: str,
    title: str,
    detail: str | None,
    errors: list[dict[str, Any]] | None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ProblemDetail(
        status=status,
        code=code,
        title=title,
        detail=detail,
        request_id=_request_id(request),
        errors=errors,
    )
    return JSONResponse(
        status_code=status,
        content=body.model_dump(exclude_none=True),
        media_type="application/problem+json",
        headers=headers,
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(NexGaugeError)
    async def _nexgauge_error(_: Request, exc: NexGaugeError) -> JSONResponse:
        headers: dict[str, str] | None = None
        if isinstance(exc, RateLimitError) and exc.retry_after is not None:
            headers = {"Retry-After": str(exc.retry_after)}
        return _problem_response(
            _, exc.status_code, exc.code, exc.title, exc.detail, exc.errors, headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(str(p) for p in err["loc"]), "message": err["msg"]}
            for err in exc.errors()
        ]
        return _problem_response(
            request,
            422,
            "validation_failed",
            "Validation failed",
            "One or more fields failed validation.",
            errors,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Map known statuses to stable codes; never leak internals.
        code_map = {
            400: "bad_request",
            401: "unauthenticated",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            409: "conflict",
            413: "request_too_large",
            422: "validation_failed",
            429: "rate_limited",
        }
        detail = exc.detail if isinstance(exc.detail, str) else None
        return _problem_response(
            request,
            exc.status_code,
            code_map.get(exc.status_code, "http_error"),
            exc.detail if isinstance(exc.detail, str) else "HTTP error",
            detail,
            None,
            exc.headers,
        )

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:  # noqa: BLE001 - last resort
        # Never leak internals. The request_id lets an operator correlate logs.
        return _problem_response(
            request,
            500,
            "internal_error",
            "Internal error",
            "An unexpected error occurred. Quote the request id when reporting.",
            None,
        )
