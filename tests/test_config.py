"""Config validation — no DB needed."""

import pytest

import config


def _set(monkeypatch, **kw):
    for k, v in kw.items():
        monkeypatch.setattr(config, k, v)


def test_local_requires_only_database_url(monkeypatch):
    _set(monkeypatch, APP_ENV="local", DATABASE_URL="postgresql://u:x@h/db")
    assert config.validate() == []
    _set(monkeypatch, DATABASE_URL=None)
    assert any("DATABASE_URL" in e for e in config.validate())


def test_unknown_env_rejected(monkeypatch):
    _set(monkeypatch, APP_ENV="prod", DATABASE_URL="postgresql://u:x@h/db")
    assert any("APP_ENV" in e for e in config.validate())


@pytest.mark.parametrize("env", ["staging", "production"])
def test_deployed_rejects_missing_auth_and_placeholder_secrets(monkeypatch, env):
    _set(
        monkeypatch,
        APP_ENV=env,
        DATABASE_URL="postgresql://u:s3cr3t-real@h/db",
        AUTH_ISSUER="",
        AUTH_AUDIENCE="",
        AUTH_JWKS_URL="",
    )
    errs = " ".join(config.validate())
    assert all(n in errs for n in ("AUTH_ISSUER", "AUTH_AUDIENCE", "AUTH_JWKS_URL"))
    _set(
        monkeypatch,
        AUTH_ISSUER="https://idp.example/",
        AUTH_AUDIENCE="pis",
        AUTH_JWKS_URL="https://idp.example/jwks",
        DATABASE_URL="postgresql://pis_user:pis_password@h/db",
    )
    assert any("DATABASE_URL" in e and "placeholder" in e for e in config.validate())
    _set(monkeypatch, DATABASE_URL="postgresql://u:s3cr3t-real@h/db")
    assert config.validate() == []


@pytest.mark.parametrize("env", ["local", "test", "staging", "production"])
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("approved", [False, True])
def test_calendar_needs_approval_only_when_deployed(monkeypatch, env, enabled, approved):
    _set(
        monkeypatch,
        APP_ENV=env,
        DATABASE_URL="postgresql://u:s3cr3t-real@h/db",
        AUTH_ISSUER="https://idp.example/",
        AUTH_AUDIENCE="pis",
        AUTH_JWKS_URL="https://idp.example/jwks",
        GITHUB_CALENDAR_ENABLED=enabled,
        GITHUB_CALENDAR_APPROVED=approved,
    )
    blocked = env in ("staging", "production") and enabled and not approved
    assert any("GITHUB_CALENDAR_APPROVED" in e for e in config.validate()) is blocked
    assert (config.validate() != []) is blocked


def test_calendar_default_is_off():
    import importlib
    import os

    old = {
        k: os.environ.pop(k, None) for k in ("GITHUB_CALENDAR_ENABLED", "GITHUB_CALENDAR_APPROVED")
    }
    saved = dict(
        vars(config)
    )  # reload re-reads env, wiping conftest's AUTH_* and the test DATABASE_URL
    try:
        importlib.reload(config)
        assert config.GITHUB_CALENDAR_ENABLED is False and config.GITHUB_CALENDAR_APPROVED is False
    finally:
        for k, v in old.items():
            if v is not None:
                os.environ[k] = v
        importlib.reload(config)
        vars(config).update(saved)
        assert config.AUTH_ISSUER == saved["AUTH_ISSUER"]


@pytest.mark.parametrize(
    "binding,aud,cid,expect",
    [
        ("audience", "pis", "", None),
        ("audience", "", "", "AUTH_AUDIENCE must be set"),
        ("audience", "pis", "abc", "AUTH_CLIENT_ID must be unset"),
        ("client_id", "", "abc", None),
        ("client_id", "", "", "AUTH_CLIENT_ID must be set"),
        ("client_id", "pis", "abc", "AUTH_AUDIENCE must be unset"),
        ("", "pis", "", "AUTH_TOKEN_BINDING must be"),
    ],
)
def test_auth_binding_config(monkeypatch, binding, aud, cid, expect):
    _set(
        monkeypatch,
        APP_ENV="staging",
        DATABASE_URL="postgresql://u:s3cr3t-real@h/db",
        AUTH_ISSUER="https://idp.example/",
        AUTH_JWKS_URL="https://idp.example/jwks",
        AUTH_TOKEN_BINDING=binding,
        AUTH_AUDIENCE=aud,
        AUTH_CLIENT_ID=cid,
    )
    errs = " ".join(config.validate())
    assert (expect in errs) if expect else errs == ""
    assert config.auth_configured() is (expect is None)


def test_errors_never_contain_secret_values(monkeypatch):
    _set(monkeypatch, APP_ENV="production", DATABASE_URL="postgresql://u:topsecretpw@h/db")
    assert "topsecretpw" not in " ".join(config.validate())


def test_seed_only_outside_deployed_envs(monkeypatch):
    for env, ok in [("local", True), ("test", True), ("staging", False), ("production", False)]:
        _set(monkeypatch, APP_ENV=env)
        assert config.seed_allowed() is ok


@pytest.mark.parametrize("env,bad", [("local", False), ("staging", True), ("production", True)])
def test_wildcard_cors_rejected_when_deployed(monkeypatch, env, bad):
    _set(
        monkeypatch,
        APP_ENV=env,
        DATABASE_URL="postgresql://u:s3cr3t-real@h/db",
        AUTH_ISSUER="https://idp.example/",
        AUTH_AUDIENCE="pis",
        AUTH_JWKS_URL="https://idp.example/jwks",
        CORS_ALLOWED_ORIGINS=["*"],
    )
    assert any("CORS_ALLOWED_ORIGINS" in e for e in config.validate()) is bad
