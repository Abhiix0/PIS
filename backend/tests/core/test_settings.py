"""Settings: production refuses wildcard CORS."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from nexgauge.core.settings import Settings


def test_local_allows_wildcard_cors():
    s = Settings(app_env="local", cors_origins=["*"])
    assert "*" in s.cors_origins


def test_production_rejects_wildcard_cors():
    with pytest.raises((ValidationError, ValueError)):
        Settings(app_env="production", cors_origins=["*"])


def test_production_accepts_explicit_origins():
    s = Settings(
        app_env="production",
        database_url="postgresql+psycopg://user:pass@localhost/db",
        cors_origins=["tauri://localhost", "https://api.example.com"],
        auth_issuer="https://identity.example.test",
        auth_audience="nexgauge-api",
        auth_jwks_url="https://identity.example.test/.well-known/jwks.json",
    )
    assert s.is_production
    assert "*" not in s.cors_origins


def test_cors_origins_split_from_string():
    s = Settings(app_env="test", cors_origins="a, b ,c")
    assert s.cors_origins == ["a", "b", "c"]


def test_local_defaults_allow_supported_desktop_loopback_origins():
    s = Settings(_env_file=None)
    assert "http://localhost:1420" in s.cors_origins
    assert "http://127.0.0.1:1420" in s.cors_origins
    assert "tauri://localhost" in s.cors_origins
    assert "http://tauri.localhost" in s.cors_origins


def test_cors_origins_split_from_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:1420,tauri://localhost")

    s = Settings()

    assert s.cors_origins == ["http://localhost:1420", "tauri://localhost"]


def test_partial_oidc_configuration_is_rejected():
    with pytest.raises((ValidationError, ValueError), match="must be set together"):
        Settings(app_env="local", auth_issuer="https://identity.example.test")


def test_production_requires_database_and_oidc_configuration():
    with pytest.raises((ValidationError, ValueError), match="DATABASE_URL"):
        Settings(app_env="production", database_url=None)


def test_production_requires_oidc_settings_with_database():
    with pytest.raises((ValidationError, ValueError), match="OIDC verification"):
        Settings(app_env="production", database_url="postgresql+psycopg://u:p@localhost/db")


def test_staging_requires_complete_auth_configuration():
    with pytest.raises((ValidationError, ValueError), match="OIDC verification"):
        Settings(app_env="staging", database_url="postgresql+psycopg://u:p@localhost/db")


def test_production_requires_explicit_browser_origins():
    settings = {
        "database_url": "postgresql+psycopg://user@localhost/db",
        "auth_issuer": "https://accounts.google.com",
        "auth_audience": "desktop-test-client",
        "auth_jwks_url": "https://www.googleapis.com/oauth2/v3/certs",
    }
    assert Settings(app_env="production", **settings).cors_origins == []
    with pytest.raises(ValidationError, match="Production CORS origins"):
        Settings(app_env="production", cors_origins=["http://127.0.0.1:1420"], **settings)


def test_database_password_is_encoded_for_connection_and_hidden_from_repr(monkeypatch):
    monkeypatch.setenv("DATABASE_PASSWORD", "password@with:separators")
    settings = Settings(database_url="postgresql+psycopg://user@localhost/db")
    assert (
        settings.database_url
        == "postgresql+psycopg://user:password%40with%3Aseparators@localhost/db"
    )
    assert "separators" not in repr(settings)
