"""OIDC verification, provisioning, profile isolation and onboarding integration tests."""

from __future__ import annotations

import time
from collections.abc import Iterator
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from nexgauge.app.main import create_app
from nexgauge.core.db import get_session
from nexgauge.core.settings import Settings, get_settings
from nexgauge.identity import auth
from tests.db.conftest import get_test_db_url

ISSUER = "https://identity.example.test"
AUDIENCE = "nexgauge-desktop"


@pytest.fixture(scope="module")
def signing_keys() -> tuple[object, object]:
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private, private.public_key()


@pytest.fixture()
def identity_client(monkeypatch: pytest.MonkeyPatch, signing_keys) -> Iterator[TestClient]:
    private, public = signing_keys

    class FakeJwks:
        @staticmethod
        def get_signing_key_from_jwt(_: str) -> SimpleNamespace:
            return SimpleNamespace(key=public)

    monkeypatch.setattr(auth, "_jwks_client", lambda _: FakeJwks())
    settings = Settings(
        app_env="test",
        auth_issuer=ISSUER,
        auth_audience=AUDIENCE,
        auth_jwks_url="https://identity.example.test/.well-known/jwks.json",
    )
    engine = create_engine(get_test_db_url(), future=True)
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    application = create_app(settings)

    def override_session() -> Iterator[Session]:
        yield session

    application.dependency_overrides[get_session] = override_session
    application.dependency_overrides[get_settings] = lambda: settings
    with TestClient(application) as client:
        client.private_key = private
        yield client
    session.close()
    outer.rollback()
    connection.close()
    engine.dispose()


def bearer(
    client: TestClient,
    *,
    subject: str = "student-1",
    issuer: str = ISSUER,
    audience: str | list[str] = AUDIENCE,
    issued_at: int | None = None,
    expires_at: int | None = None,
    email: str | None = "student@example.test",
    private_key=None,
) -> dict[str, str]:
    now = int(time.time())
    claims: dict[str, object] = {
        "iss": issuer,
        "sub": subject,
        "aud": audience,
        "iat": issued_at if issued_at is not None else now - 10,
        "exp": expires_at if expires_at is not None else now + 600,
    }
    if email is not None:
        claims["email"] = email
    token = jwt.encode(claims, private_key or client.private_key, algorithm="RS256")
    return {"Authorization": f"Bearer {token}"}


def test_protected_routes_reject_anonymous_requests(identity_client: TestClient) -> None:
    response = identity_client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_google_issuer_alias_provisions_under_the_canonical_issuer(
    identity_client: TestClient,
) -> None:
    google_settings = Settings(
        app_env="test",
        auth_issuer="https://accounts.google.com",
        auth_audience=AUDIENCE,
        auth_jwks_url="https://www.googleapis.com/oauth2/v3/certs",
    )
    identity_client.app.dependency_overrides[get_settings] = lambda: google_settings
    response = identity_client.get(
        "/api/v1/me",
        headers=bearer(identity_client, subject="google-alias-user", issuer="accounts.google.com"),
    )
    assert response.status_code == 200
    assert response.json()["email"] == "student@example.test"
    canonical = identity_client.get(
        "/api/v1/me",
        headers=bearer(
            identity_client,
            subject="google-alias-user",
            issuer="https://accounts.google.com",
        ),
    )
    assert canonical.status_code == 200
    assert canonical.json()["user_id"] == response.json()["user_id"]


@pytest.mark.parametrize(
    ("claims", "status"),
    [
        ({"exp": int(time.time()) - 5}, 401),
        ({"iss": "https://wrong.example.test"}, 401),
        ({"aud": "another-client"}, 401),
    ],
)
def test_expired_wrong_issuer_and_wrong_audience_are_rejected(
    identity_client: TestClient, signing_keys, claims: dict[str, object], status: int
) -> None:
    private, _ = signing_keys
    now = int(time.time())
    payload: dict[str, object] = {
        "iss": ISSUER,
        "sub": "invalid-token-test",
        "aud": AUDIENCE,
        "iat": now - 10,
        "exp": now + 600,
    }
    payload.update(claims)
    token = jwt.encode(payload, private, algorithm="RS256")
    response = identity_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == status


def test_bad_signature_is_rejected(identity_client: TestClient, signing_keys) -> None:
    other_private, _ = rsa.generate_private_key(public_exponent=65537, key_size=2048), None
    headers = bearer(identity_client, private_key=other_private)
    assert identity_client.get("/api/v1/me", headers=headers).status_code == 401


def test_user_provisioning_is_unique_per_issuer_and_subject(identity_client: TestClient) -> None:
    headers = bearer(identity_client, email=None)
    first = identity_client.get("/api/v1/me", headers=headers)
    second = identity_client.get("/api/v1/me", headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json()["user_id"] == second.json()["user_id"]
    assert first.json()["email"] is None
    wrong_issuer = identity_client.get(
        "/api/v1/me", headers=bearer(identity_client, issuer="https://other.example.test")
    )
    assert wrong_issuer.status_code == 401


def test_profile_updates_direction_validation_and_onboarding_persist(
    identity_client: TestClient,
) -> None:
    headers = bearer(identity_client)
    assert (
        identity_client.post("/api/v1/me/onboarding/complete", headers=headers).status_code == 409
    )
    directions = identity_client.get("/api/v1/directions", headers=headers)
    assert directions.status_code == 200
    assert {item["key"] for item in directions.json()} == {"backend", "general_software"}

    payload = {
        "display_name": "Ada Student",
        "institution": "Example University",
        "degree_field": "Computer Science",
        "graduation_year": 2027,
        "cgpa": 8.4,
        "direction_key": "backend",
    }
    saved = identity_client.put("/api/v1/me/profile", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    assert saved.json()["institution"] == payload["institution"]
    assert saved.json()["degree_field"] == payload["degree_field"]
    assert saved.json()["direction_key"] == "backend"
    assert saved.json()["created_at"]
    assert saved.json()["updated_at"]

    completed = identity_client.post("/api/v1/me/onboarding/complete", headers=headers)
    assert completed.status_code == 200
    assert completed.json()["onboarding_complete"] is True
    completed_at = completed.json()["profile"]["onboarding_completed_at"]
    assert completed_at
    assert identity_client.get("/api/v1/me", headers=headers).json()["onboarding_complete"] is True

    payload.update(display_name="Ada Lovelace", direction_key="general_software", cgpa=None)
    updated = identity_client.put("/api/v1/me/profile", headers=headers, json=payload)
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "Ada Lovelace"
    assert updated.json()["direction_key"] == "general_software"
    assert updated.json()["cgpa"] is None
    assert identity_client.get("/api/v1/me", headers=headers).json()["profile"] == updated.json()
    assert updated.json()["onboarding_completed_at"] == completed_at


def test_invalid_profile_and_direction_are_rejected(identity_client: TestClient) -> None:
    headers = bearer(identity_client)
    bad_direction = identity_client.put(
        "/api/v1/me/profile",
        headers=headers,
        json={"display_name": "Student", "direction_key": "not-a-direction"},
    )
    assert bad_direction.status_code == 422
    bad_cgpa = identity_client.put(
        "/api/v1/me/profile",
        headers=headers,
        json={"display_name": "Student", "cgpa": 11, "direction_key": "backend"},
    )
    assert bad_cgpa.status_code == 422


def test_profiles_are_isolated_and_client_cannot_choose_user_id(
    identity_client: TestClient,
) -> None:
    first_headers = bearer(identity_client, subject="owner-1")
    second_headers = bearer(identity_client, subject="owner-2")
    saved = identity_client.put(
        "/api/v1/me/profile",
        headers=first_headers,
        json={"display_name": "Owner One", "direction_key": "backend"},
    )
    assert saved.status_code == 200
    second_account = identity_client.get("/api/v1/me", headers=second_headers)
    assert second_account.status_code == 200
    assert second_account.json()["profile"] is None
    forged = identity_client.put(
        "/api/v1/me/profile",
        headers=second_headers,
        json={
            "display_name": "Owner Two",
            "direction_key": "backend",
            "user_id": saved.json()["user_id"],
        },
    )
    assert forged.status_code == 422


def test_logout_revokes_previously_issued_access_token(identity_client: TestClient) -> None:
    headers = bearer(identity_client, subject="logout-user", issued_at=int(time.time()) - 120)
    assert identity_client.get("/api/v1/me", headers=headers).status_code == 200
    assert identity_client.post("/auth/logout", headers=headers).status_code == 204
    assert identity_client.get("/api/v1/me", headers=headers).status_code == 401
