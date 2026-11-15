"""Shared test fixtures for the NexGauge backend.

Tests run from the `backend/` directory so `Settings` does not pick up the
legacy root `.env`.
"""

from __future__ import annotations

import os

# Ensure a non-local environment for all tests unless a test overrides it.
os.environ.setdefault("APP_ENV", "test")

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel

from nexgauge.app.main import create_app
from nexgauge.core.settings import Settings


class EchoModel(BaseModel):
    name: str


def build_app(**settings_overrides: object):
    settings = Settings(app_env="test", **settings_overrides)  # type: ignore[arg-type]
    app = create_app(settings)

    test_router = APIRouter()

    @test_router.post("/_test/echo")
    async def echo(body: EchoModel) -> EchoModel:
        return body

    @test_router.get("/_test/boom")
    async def boom() -> dict[str, str]:
        msg = "kaboom"
        raise RuntimeError(msg)

    app.include_router(test_router)
    return app


@pytest.fixture()
def app():
    return build_app()


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def client_no_raise(app):
    # Inspect actual error responses without TestClient re-raising server errors.
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
