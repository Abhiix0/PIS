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
        cors_origins=["tauri://localhost", "https://api.example.com"],
    )
    assert s.is_production
    assert "*" not in s.cors_origins


def test_cors_origins_split_from_string():
    s = Settings(app_env="test", cors_origins="a, b ,c")
    assert s.cors_origins == ["a", "b", "c"]


def test_cors_origins_split_from_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:1420,tauri://localhost")

    s = Settings()

    assert s.cors_origins == ["http://localhost:1420", "tauri://localhost"]
