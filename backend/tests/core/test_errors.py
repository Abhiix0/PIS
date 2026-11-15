"""Problem+json shape for 404, 422 and an injected unexpected error."""

from __future__ import annotations


def _is_problem(resp) -> dict:  # type: ignore[no-untyped-def]
    assert resp.headers["content-type"].startswith("application/problem+json")
    body = resp.json()
    assert "code" in body
    assert "title" in body
    assert "status" in body
    return body


def test_not_found_is_problem_json(client):
    resp = client.get("/does-not-exist")
    assert resp.status_code == 404
    body = _is_problem(resp)
    assert body["code"] == "not_found"
    assert body["status"] == 404
    # request_id is always present (set by middleware)
    assert "request_id" in body and body["request_id"]


def test_validation_error_is_problem_json(client):
    resp = client.post("/_test/echo", json={"wrong": 1})
    assert resp.status_code == 422
    body = _is_problem(resp)
    assert body["code"] == "validation_failed"
    assert body["errors"] is not None
    assert any("name" in e["field"] for e in body["errors"])


def test_unexpected_error_is_internal_error_no_internals(client_no_raise):
    resp = client_no_raise.get("/_test/boom")
    assert resp.status_code == 500
    body = _is_problem(resp)
    assert body["code"] == "internal_error"
    text = resp.text
    # internals must not leak
    assert "kaboom" not in text
    assert "Traceback" not in text
    assert "RuntimeError" not in text


def test_health_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
