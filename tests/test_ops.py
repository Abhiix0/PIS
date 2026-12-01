"""Phase 15: readiness probe and structured logs (DB-free)."""

import json
import logging
from unittest.mock import patch

from fastapi.testclient import TestClient

import config
from app.logger import JsonFormatter
from app.main import app
from tests.conftest import bearer, make_token

client = TestClient(app)


def test_ready_ok():
    with (
        patch("app.main.get_connection") as gc,
        patch("app.main.pending", return_value=[]),
        patch("app.main.active_version", return_value="v1"),
    ):
        gc.return_value.__enter__.return_value = object()
        r = client.get("/health/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready"}


def test_ready_503_on_pending_migrations():
    with (
        patch("app.main.get_connection") as gc,
        patch("app.main.pending", return_value=["009.sql"]),
        patch("app.main.active_version", side_effect=RuntimeError("none")),
    ):
        gc.return_value.__enter__.return_value = object()
        r = client.get("/health/ready")
    assert r.status_code == 503 and r.json()["problems"] == ["migrations"]


def test_ready_503_when_db_down():
    with (
        patch("app.main.get_connection", side_effect=RuntimeError("down")),
        patch("app.main.active_version", return_value="v1"),
    ):
        r = client.get("/health/ready")
    assert r.status_code == 503 and r.json()["problems"] == ["database"]


def test_json_log_carries_request_id():
    rec = logging.LogRecord("pis", logging.INFO, __file__, 1, "hello", None, None)
    rec.request_id = "abc123"
    out = json.loads(JsonFormatter().format(rec))
    assert out["request_id"] == "abc123" and out["msg"] == "hello" and out["level"] == "INFO"


def _staging(monkeypatch):
    monkeypatch.setattr("config.APP_ENV", "staging")


def test_local_ready_without_model():
    with (
        patch("app.main.get_connection") as gc,
        patch("app.main.pending", return_value=[]),
        patch("app.main.active_version", side_effect=RuntimeError("none")),
    ):
        gc.return_value.__enter__.return_value = object()
        r = client.get("/health/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready"}


def test_staging_ready_without_model(monkeypatch):
    _staging(monkeypatch)
    with (
        patch("app.main.get_connection") as gc,
        patch("app.main.pending", return_value=[]),
        patch("app.main.active_version", side_effect=RuntimeError("none")),
    ):
        gc.return_value.__enter__.return_value = object()
        r = client.get("/health/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready"}


def test_staging_ready_still_needs_db_and_migrations(monkeypatch):
    _staging(monkeypatch)
    with (
        patch("app.main.get_connection") as gc,
        patch("app.main.pending", return_value=["009.sql"]),
    ):
        gc.return_value.__enter__.return_value = object()
        r = client.get("/health/ready")
    assert r.status_code == 503 and r.json()["problems"] == ["migrations"]


def test_staging_detailed_reports_model_none(monkeypatch):
    _staging(monkeypatch)
    with (
        patch("app.main.check_db_connection", return_value=True),
        patch("app.main.get_connection", side_effect=RuntimeError("x")),
        patch("app.main.active_version", side_effect=RuntimeError("none")),
    ):
        body = client.get("/health/detailed").json()
    assert body["model_version"] == "none" and body["status"] == "ok"


def _lifespan(monkeypatch, env, load_active):
    monkeypatch.setattr("config.APP_ENV", env)
    monkeypatch.setattr("config.DATABASE_URL", "postgresql://u:s3cr3t-real@h/db")
    monkeypatch.setattr("config.AUTH_ISSUER", "https://idp.example/")
    monkeypatch.setattr("config.AUTH_AUDIENCE", "pis")
    monkeypatch.setattr("config.AUTH_JWKS_URL", "https://idp.example/jwks")
    with (
        patch("app.main.check_db_connection", return_value=True),
        patch("app.main.get_connection"),
        patch("app.main.pending", return_value=[]),
        patch("app.main.close_pool"),
    ):
        with TestClient(app):
            pass


def test_staging_starts_without_model(monkeypatch):
    _lifespan(monkeypatch, "staging", RuntimeError("no bundle"))


def test_local_starts_without_model(monkeypatch):
    _lifespan(monkeypatch, "local", RuntimeError("no bundle"))


def test_cors_allowed_origin_and_preflight(monkeypatch):
    origin = "http://tauri.localhost"
    from starlette.middleware.cors import CORSMiddleware

    cors = next(m for m in app.user_middleware if m.cls is CORSMiddleware)
    monkeypatch.setitem(cors.kwargs, "allow_origins", [origin])
    app.middleware_stack = None  # rebuild with the patched allowlist
    try:
        pre = client.options(
            "/api/v1/me",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        assert pre.status_code == 200
        assert pre.headers["access-control-allow-origin"] == origin
        assert "authorization" in pre.headers["access-control-allow-headers"].lower()
        other = client.options(
            "/api/v1/me",
            headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"},
        )
        assert "access-control-allow-origin" not in other.headers
        r = client.get("/api/v1/me", headers={"Origin": origin})
        assert r.status_code == 401 and r.json()["error"]["code"] == "unauthenticated"
        assert r.headers["access-control-allow-origin"] == origin
    finally:
        app.middleware_stack = None


def test_cors_test_config_ignores_developer_env():
    from starlette.middleware.cors import CORSMiddleware

    cors = next(m for m in app.user_middleware if m.cls is CORSMiddleware)
    assert config.CORS_ALLOWED_ORIGINS == [] and cors.kwargs["allow_origins"] == []


def test_cors_default_denies_every_origin():
    r = client.get("/health", headers={"Origin": "http://tauri.localhost"})
    assert "access-control-allow-origin" not in r.headers


def test_logs_carry_the_request_id_and_never_the_bearer_token(caplog):
    token = make_token("log-check", aud="wrong-audience")  # rejected before any DB access
    with caplog.at_level(logging.INFO, logger="pis"):
        r = client.get("/api/v1/me", headers={**bearer(token), "X-Request-ID": "rid-log-1"})
    assert r.headers["x-request-id"] == "rid-log-1"
    text = " ".join(
        f"{rec.getMessage()} {rec.__dict__.get('request_id')}" for rec in caplog.records
    )
    assert "rid-log-1" in text and token not in text and "Bearer" not in text


def test_unhandled_error_is_logged_with_its_request_id_and_not_returned(caplog):
    quiet = TestClient(app, raise_server_exceptions=False)
    with (
        caplog.at_level(logging.ERROR, logger="pis"),
        patch("app.main.check_db_connection", side_effect=RuntimeError("secret-internal")),
    ):
        r = quiet.get("/health/detailed", headers={"X-Request-ID": "rid-err-1"})
    assert r.status_code == 500 and "secret-internal" not in r.text
    assert r.json()["error"]["request_id"] == "rid-err-1"
    assert any("rid-err-1" in rec.getMessage() for rec in caplog.records)


def test_dead_pooled_connection_is_replaced_not_surfaced():
    from psycopg2 import OperationalError

    from ingest import db_connection

    class Conn:
        def __init__(self, dead):
            self.dead, self.closed = dead, False

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql):
            if self.dead:
                raise OperationalError("server closed the connection")

        def rollback(self):
            pass

    class Pool:
        def __init__(self):
            self.conns = [Conn(True), Conn(False)]
            self.discarded = []

        def getconn(self):
            return self.conns.pop(0)

        def putconn(self, conn, close=False):
            self.discarded.append((conn, close))

    p = Pool()
    with patch.object(db_connection, "_get_pool", return_value=p):
        live = db_connection._checkout()
    assert live.dead is False and p.discarded[0][1] is True


def test_scale_features_rejects_empty_frame():
    import pandas as pd
    import pytest

    from features.compute import scale_features

    with pytest.raises(ValueError, match="no students"):
        scale_features(pd.DataFrame())


def test_entrypoint_ml_pipeline_is_opt_in():
    from pathlib import Path

    sh = Path("entrypoint.sh").read_text()
    guard = sh.index("LOCAL_ML_BOOTSTRAP:-false")
    assert (
        guard
        < sh.index("python -m ml.train")
        < sh.index("exec uvicorn app.main:app --host 0.0.0.0 --port 8000\n", guard)
    )
    assert "python -m features.compute" in sh[guard:]
