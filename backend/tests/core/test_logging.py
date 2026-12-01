"""Logging must never contain Authorization headers or request bodies."""

from __future__ import annotations

import logging

from nexgauge.core.logging import JsonFormatter, RedactingFilter, setup_logging


def test_authorization_header_not_logged(client, caplog):
    caplog.set_level(logging.INFO)
    client.get("/health", headers={"Authorization": "Bearer secret-token-xyz"})
    for record in caplog.records:
        msg = record.getMessage()
        assert "Bearer secret-token-xyz" not in msg
        assert "secret-token-xyz" not in msg


def test_redacting_filter_strips_authorization():
    setup_logging()
    record = logging.LogRecord(
        name="x",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="Authorization: Bearer leak\ncookie: a=b",
        args=(),
        exc_info=None,
    )
    filt = RedactingFilter()
    assert filt.filter(record)
    out = record.getMessage()
    assert "Bearer leak" not in out
    assert "[redacted]" in out
    assert "a=b" not in out


def test_redacting_filter_handles_overlapping_and_repeated_headers():
    record = logging.LogRecord(
        name="x",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="proxy-authorization: bearer one\nauthorization: bearer two\nx-auth-token: three",
        args=(),
        exc_info=None,
    )

    assert RedactingFilter().filter(record)
    out = record.getMessage()
    assert "bearer one" not in out
    assert "bearer two" not in out
    assert "three" not in out
    assert out.count("[redacted]") == 3


def test_json_formatter_emits_request_id():
    from nexgauge.core.logging import request_id_var

    request_id_var.set("rid-123")
    try:
        record = logging.LogRecord(
            name="x",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="hello",
            args=(),
            exc_info=None,
        )
        line = JsonFormatter().format(record)
        assert '"request_id": "rid-123"' in line
        assert '"message": "hello"' in line
    finally:
        request_id_var.set(None)
