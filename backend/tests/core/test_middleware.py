"""Request-id middleware and body-size cap behavior."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import build_app


def test_request_id_generated_and_echoed(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    rid = resp.headers.get("x-request-id")
    assert rid and len(rid) > 0


def test_request_id_accepted_when_well_formed(client):
    rid = "abc-123.456_789"
    resp = client.get("/health", headers={"X-Request-ID": rid})
    assert resp.headers["x-request-id"] == rid


def test_malformed_request_id_is_replaced(client):
    bad = "has spaces and punctuation!"
    resp = client.get("/health", headers={"X-Request-ID": bad})
    rid = resp.headers["x-request-id"]
    assert rid != bad
    assert " " not in rid


def test_body_size_cap_rejects_large_body():
    app = build_app(max_request_body_bytes=16)
    with TestClient(app) as c:
        resp = c.post("/_test/echo", json={"name": "x" * 200})
        assert resp.status_code == 413
        assert resp.headers["content-type"].startswith("application/problem+json")
        body = resp.json()
        assert body["code"] == "request_too_large"
        assert "request_id" in body


def test_body_size_cap_allows_small_body():
    app = build_app(max_request_body_bytes=4096)
    with TestClient(app) as c:
        resp = c.post("/_test/echo", json={"name": "ok"})
        assert resp.status_code == 200


def test_desktop_origin_can_preflight_authenticated_profile_updates(client):
    resp = client.options(
        "/api/v1/me/profile",
        headers={
            "Origin": "http://localhost:1420",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://localhost:1420"
    assert "authorization" in resp.headers["access-control-allow-headers"].lower()
    assert "PUT" in resp.headers["access-control-allow-methods"]


def test_loopback_ip_origin_can_preflight_authorized_requests(client):
    resp = client.options(
        "/api/v1/me/profile",
        headers={
            "Origin": "http://127.0.0.1:1420",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://127.0.0.1:1420"
    assert "authorization" in resp.headers["access-control-allow-headers"].lower()
    assert "PUT" in resp.headers["access-control-allow-methods"]


def test_tauri_webview_origins_are_allowed(client):
    for origin in ("tauri://localhost", "http://tauri.localhost"):
        resp = client.get("/health", headers={"Origin": origin})
        assert resp.status_code == 200
        assert resp.headers["access-control-allow-origin"] == origin


def test_cors_does_not_allow_arbitrary_origins(client):
    resp = client.get("/health", headers={"Origin": "https://untrusted.example"})
    assert resp.status_code == 200
    assert "access-control-allow-origin" not in resp.headers
