"""Pure-ASGI middleware: request id, body-size cap, request logging.

These are written as raw ASGI middleware (not BaseHTTPMiddleware) to avoid the
anyio portal thread machinery that can deadlock under TestClient and to keep the
request path allocation-free.

The request-id is accepted from a well-formed `X-Request-ID` header or generated,
attached to `scope["state"].request_id` (so `request.state.request_id` works in
handlers), echoed in the response, and put in a contextvar so structured logs
carry it. The body-size cap covers both fixed-length (Content-Length) and
chunked bodies. The logging middleware records route, status and duration but
never headers or bodies.
"""

from __future__ import annotations

import json
import logging
import re
import time
import uuid

from starlette.datastructures import State
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from nexgauge.core.logging import request_id_var, setup_logging

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._:\-]{1,128}$")
_LOGGER = logging.getLogger("nexgauge.http")


def _valid_request_id(value: str | None) -> bool:
    if value is None:
        return False
    return _REQUEST_ID_RE.fullmatch(value) is not None


def _request_id_from_scope(scope: Scope) -> str | None:
    state = scope.get("state")
    return getattr(state, "request_id", None) if state is not None else None


def _ensure_state(scope: Scope) -> State:
    state = scope.get("state")
    if not isinstance(state, State):
        state = State()
        scope["state"] = state
    return state


def _problem_body(status: int, code: str, title: str, detail: str, scope: Scope) -> bytes:
    body: dict[str, object] = {
        "type": "about:blank",
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
    }
    rid = _request_id_from_scope(scope)
    if rid:
        body["request_id"] = rid
    return json.dumps(body).encode("utf-8")


class RequestIDMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw = None
        for key, value in scope.get("headers", ()):
            if key == b"x-request-id":
                raw = value
                break
        rid: str = raw.decode("ascii", "replace") if raw else ""
        if not _valid_request_id(rid):
            rid = uuid.uuid4().hex

        _ensure_state(scope).request_id = rid
        token = request_id_var.set(rid)
        rid_bytes = rid.encode("ascii")

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", rid_bytes))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            request_id_var.reset(token)


class BodySizeLimitMiddleware:
    """Reject requests whose body exceeds the configured cap.

    Covers fixed-length (Content-Length) and chunked bodies. For chunked bodies
    the body is buffered (bounded by the cap) and replayed to the app. Returns
    problem+json directly via the ASGI `send` callable.
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_length: int | None = None
        for key, value in scope.get("headers", ()):
            if key == b"content-length":
                try:
                    content_length = int(value)
                except ValueError:
                    content_length = None
                break

        if content_length is not None:
            if content_length > self.max_bytes:
                await self._reject(send, scope)
                return
            await self.app(scope, receive, send)
            return

        # No Content-Length: chunked transfer. Buffer and count.
        buffered = bytearray()
        too_large = False
        while True:
            message = await receive()
            if message["type"] == "http.request":
                buffered.extend(message.get("body", b""))
                if len(buffered) > self.max_bytes:
                    too_large = True
                    break
                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                return
            else:  # pragma: no cover - unexpected message type
                break

        if too_large:
            await self._reject(send, scope)
            return

        body_bytes = bytes(buffered)
        consumed = False

        async def replay_receive() -> Message:
            nonlocal consumed
            if not consumed:
                consumed = True
                return {"type": "http.request", "body": body_bytes, "more_body": False}
            return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, replay_receive, send)

    async def _reject(self, send: Send, scope: Scope) -> None:
        body = _problem_body(
            413,
            "request_too_large",
            "Request too large",
            f"Request body exceeds the {self.max_bytes}-byte limit.",
            scope,
        )
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/problem+json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        setup_logging()
        start = time.perf_counter()
        method = scope.get("method", "")
        path = scope.get("path", "")
        status_holder = {"status": 500}

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = message.get("status", 500)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            self._log(method, path, 500, start)
            raise
        self._log(method, path, status_holder["status"], start)

    @staticmethod
    def _log(method: str, path: str, status: int, start: float) -> None:
        duration_ms = int((time.perf_counter() - start) * 1000)
        _LOGGER.info(
            "request completed",
            extra={
                "route": f"{method} {path}",
                "http_status": status,
                "duration_ms": duration_ms,
            },
        )
