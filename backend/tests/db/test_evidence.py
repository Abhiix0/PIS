"""Authenticated evidence collection and ownership integration coverage."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from nexgauge.app import evidence as evidence_api
from nexgauge.app import projects as projects_api
from nexgauge.app.main import create_app
from nexgauge.core import db as core_db
from nexgauge.core.db import get_session
from nexgauge.core.settings import Settings, get_settings
from nexgauge.identity import auth
from tests.db.conftest import get_test_db_url
from tests.db.test_identity_profiles import bearer

ISSUER = "https://identity.example.test"
AUDIENCE = "nexgauge-desktop"


@pytest.fixture(scope="module")
def signing_keys():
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

    def override_session():
        yield session

    application.dependency_overrides[get_session] = override_session
    application.dependency_overrides[get_settings] = lambda: settings
    with TestClient(application) as client:
        client.private_key = private
        client.db = session
        yield client
    session.close()
    outer.rollback()
    connection.close()
    engine.dispose()


class _GitHubClient:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    @contextmanager
    def stream(self, _method, url):
        yield httpx.Response(200, json={"login": url.rsplit("/", 1)[1], "public_repos": 1})


def test_evidence_routes_require_auth(identity_client: TestClient):
    assert identity_client.get("/api/v1/taxonomy/skills").status_code == 401
    assert identity_client.get("/api/v1/projects").status_code == 401
    assert identity_client.get("/api/v1/evidence").status_code == 401


def test_health_liveness_and_database_readiness(identity_client: TestClient, monkeypatch):
    engine = create_engine(get_test_db_url(), future=True)
    monkeypatch.setattr(core_db, "_engine", engine)
    try:
        assert identity_client.get("/health").status_code == 200
        assert identity_client.get("/health/ready").status_code == 200
    finally:
        engine.dispose()
        monkeypatch.setattr(core_db, "_engine", None)


def test_declarations_validate_persist_and_omit_means_unanswered(
    identity_client: TestClient,
):
    headers = bearer(identity_client, subject="evidence-declarations")
    catalog = identity_client.get("/api/v1/taxonomy/skills", headers=headers)
    assert catalog.status_code == 200 and len(catalog.json()) == 12
    saved = identity_client.put(
        "/api/v1/me/declarations",
        headers=headers,
        json={"items": [{"skill_key": "SE.testing", "level": "intermediate"}]},
    )
    assert saved.status_code == 200
    assert saved.json()[0]["strength_class"] == "declared"
    assert saved.json()[0]["payload"]["level"] == "intermediate"
    assert (
        identity_client.get("/api/v1/me/declarations", headers=headers).json()[0]["payload"][
            "skill_key"
        ]
        == "SE.testing"
    )
    invalid = identity_client.put(
        "/api/v1/me/declarations",
        headers=headers,
        json={"items": [{"skill_key": "not-a-skill", "level": "advanced"}]},
    )
    assert invalid.status_code == 422
    cleared = identity_client.put("/api/v1/me/declarations", headers=headers, json={"items": []})
    assert cleared.status_code == 200 and cleared.json() == []
    assert identity_client.get("/api/v1/me/declarations", headers=headers).json() == []


def test_project_claims_crud_and_cross_account_isolation(identity_client: TestClient):
    owner = bearer(identity_client, subject="project-owner")
    stranger = bearer(identity_client, subject="project-stranger")
    payload = {
        "title": "Course project",
        "description": "A small service.",
        "reference": "https://github.com/example/service",
        "skill_keys": ["BE.api_design"],
        "contributions": "I designed the API.",
    }
    created = identity_client.post("/api/v1/projects", headers=owner, json=payload)
    assert created.status_code == 201, created.text
    project = created.json()
    assert project["verification_status"] == "unverified"
    evidence = identity_client.get("/api/v1/evidence?source=user_submission", headers=owner).json()
    assert evidence[0]["provenance"]["verification_status"] == "unverified"
    assert (
        identity_client.get(f"/api/v1/evidence/{evidence[0]['id']}", headers=owner).status_code
        == 200
    )
    assert (
        identity_client.get(f"/api/v1/evidence/{evidence[0]['id']}", headers=stranger).status_code
        == 404
    )
    assert (
        identity_client.get(f"/api/v1/projects/{project['id']}", headers=stranger).status_code
        == 404
    )
    changed = {**payload, "title": "Updated project"}
    assert (
        identity_client.put(
            f"/api/v1/projects/{project['id']}", headers=owner, json=changed
        ).json()["title"]
        == "Updated project"
    )
    assert (
        identity_client.delete(f"/api/v1/projects/{project['id']}", headers=owner).status_code
        == 204
    )
    assert identity_client.get("/api/v1/projects", headers=owner).json() == []


def test_pinned_project_verification_emits_only_verified_owned_evidence(
    identity_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    owner = bearer(identity_client, subject="project-verification-owner")
    stranger = bearer(identity_client, subject="project-verification-stranger")
    monkeypatch.setattr(evidence_api.httpx, "Client", lambda **_: _GitHubClient())
    connected = identity_client.put(
        "/api/v1/integrations/github", headers=owner, json={"username": "octocat"}
    )
    assert connected.status_code == 200, connected.text
    profile = identity_client.put(
        "/api/v1/me/profile",
        headers=owner,
        json={"display_name": "Verification Student", "direction_key": "backend"},
    )
    assert profile.status_code == 200, profile.text
    project = identity_client.post(
        "/api/v1/projects",
        headers=owner,
        json={
            "title": "API service",
            "description": "A small API.",
            "reference": "https://github.com/octocat/service",
            "skill_keys": ["BE.api_design", "SE.testing"],
            "contributions": "I wrote the endpoints.",
        },
    ).json()
    claim_response = identity_client.put(
        f"/api/v1/projects/{project['id']}/claims",
        headers=owner,
        json={"items": [{"criterion_key": "PRJ-API-2", "pointer_path": "src/routes.py"}]},
    )
    assert claim_response.status_code == 200, claim_response.text
    bad_claim = identity_client.put(
        f"/api/v1/projects/{project['id']}/claims",
        headers=owner,
        json={"items": [{"criterion_key": "PRJ-API-2", "pointer_path": "../secrets.py"}]},
    )
    assert bad_claim.status_code == 422

    class FakeVerifier:
        def verify(self, owner_name, repo_name, connected_username, claims):
            assert (owner_name, repo_name, connected_username) == ("octocat", "service", "octocat")
            assert claims["PRJ-API-2"]["pointer_path"] == "src/routes.py"
            return {
                "repository": "octocat/service",
                "pinned_sha": "a" * 40,
                "owner_verified": True,
                "status": "succeeded",
                "safe_error_code": None,
                "results": [
                    {
                        "criterion_key": "PRJ-API-2",
                        "skill_key": "BE.api_design",
                        "level": 2,
                        "method": "H",
                        "outcome": "verified",
                        "detail": {"route_shapes": 3, "pointer_path": "src/routes.py"},
                    },
                    {
                        "criterion_key": "PRJ-TEST-2",
                        "skill_key": "SE.testing",
                        "level": 2,
                        "method": "H",
                        "outcome": "not_met",
                        "detail": {"test_case_shapes": 1},
                    },
                ],
            }

        @staticmethod
        def close():
            return None

    monkeypatch.setattr(projects_api, "PublicGitHubVerifier", FakeVerifier)
    verified = identity_client.post(f"/api/v1/projects/{project['id']}/evaluate", headers=owner)
    assert verified.status_code == 200, verified.text
    assert verified.json()["pinned_sha"] == "a" * 40
    assert verified.json()["results"][0]["outcome"] == "verified"
    latest = identity_client.get(
        f"/api/v1/projects/{project['id']}/verification/latest", headers=owner
    )
    assert latest.status_code == 200
    assert (
        identity_client.get(
            f"/api/v1/projects/{project['id']}/verification/latest", headers=stranger
        ).status_code
        == 404
    )
    evidence = identity_client.get("/api/v1/evidence?source=project_verification", headers=owner)
    assert evidence.status_code == 200
    assert len(evidence.json()) == 1
    item = evidence.json()[0]
    assert item["payload"]["level"] == 2
    assert item["provenance"]["pinned_sha"] == "a" * 40
    assert item["provenance"]["verification_status"] == "verified"
    assert (
        identity_client.get("/api/v1/evidence?source=project_verification", headers=stranger).json()
        == []
    )
    snapshot = identity_client.post("/api/v1/snapshots", headers=owner)
    assert snapshot.status_code == 201, snapshot.text
    finding = next(
        row for row in snapshot.json()["findings"] if row["skill_key"] == "BE.api_design"
    )
    assert finding["capability"] == "working"
    assert finding["evidence_status"] == "valid"
    assert any(
        reference["evidence_type"] == "project_criterion" for reference in finding["evidence_refs"]
    )
    changed = identity_client.put(
        f"/api/v1/projects/{project['id']}",
        headers=owner,
        json={
            "title": "API service",
            "description": "A small API.",
            "reference": "https://github.com/octocat/another-service",
            "skill_keys": ["BE.api_design", "SE.testing"],
            "contributions": "I wrote the endpoints.",
        },
    )
    assert changed.status_code == 200
    assert changed.json()["verification_status"] == "unverified"
    assert (
        identity_client.get(f"/api/v1/projects/{project['id']}/claims", headers=owner).json() == []
    )
    assert (
        identity_client.get("/api/v1/evidence?source=project_verification", headers=owner).json()
        == []
    )


def test_project_verification_rejects_untrusted_repository_references():
    from nexgauge.projects.github_verifier import parse_github_reference

    assert parse_github_reference("https://github.com/owner/repo.git") == ("owner", "repo")
    for value in (
        "http://github.com/owner/repo",
        "https://github.com.evil.test/owner/repo",
        "https://user@github.com/owner/repo",
        "https://github.com/owner/repo?redirect=example.test",
        "https://github.com/owner/repo/tree/main",
        "https://github.com/owner/../repo",
    ):
        with pytest.raises(ValueError):
            parse_github_reference(value)


def test_github_sync_persists_deduplicated_provenance_and_isolates_accounts(
    identity_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    headers = bearer(identity_client, subject="github-owner")
    monkeypatch.setattr(evidence_api.httpx, "Client", lambda **_: _GitHubClient())
    connected = identity_client.put(
        "/api/v1/integrations/github", headers=headers, json={"username": "octocat"}
    )
    assert connected.status_code == 200, connected.text
    records = [
        {
            "type": "github_repository",
            "key": "repo:octocat/demo",
            "payload": {"repository": "octocat/demo", "pushed_at": "2026-01-01T00:00:00Z"},
            "skills": [],
        },
        {
            "type": "repo_has_tests",
            "key": "signal:octocat/demo:repo_has_tests",
            "payload": {
                "repository": "octocat/demo",
                "observed": True,
                "rule_version": "github-tree-signals/1.0",
            },
            "skills": ["SE.testing"],
        },
    ]
    monkeypatch.setattr(
        evidence_api,
        "collect",
        lambda _username: ({"login": "octocat", "public_repos": 1}, records, 0),
    )
    first = identity_client.post("/api/v1/integrations/github/sync", headers=headers)
    assert first.status_code == 200, first.text
    data = first.json()
    assert data["status"] == "succeeded"
    items = identity_client.get("/api/v1/evidence?source=github", headers=headers).json()
    assert len(items) == 3
    assert items[0]["provenance"]["provider"] == "github_public_api"
    assert items[0]["provenance"]["sync_run_id"] == data["id"]
    assert (
        identity_client.get(
            f"/api/v1/sync-runs/{data['id']}", headers=bearer(identity_client, subject="other-user")
        ).status_code
        == 404
    )
    integration = (
        identity_client.db.query(evidence_api.Integration).filter_by(provider="github").one()
    )
    integration.last_attempt_at = datetime.now(UTC) - timedelta(hours=1)
    identity_client.db.flush()
    repeated = identity_client.post("/api/v1/integrations/github/sync", headers=headers)
    assert repeated.status_code == 200
    refreshed = identity_client.get("/api/v1/evidence?source=github", headers=headers).json()
    assert len(refreshed) == 3
    assert {item["provenance"]["sync_run_id"] for item in refreshed} == {repeated.json()["id"]}


def test_github_failed_sync_keeps_existing_observations(
    identity_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    headers = bearer(identity_client, subject="github-failure-owner")
    monkeypatch.setattr(evidence_api.httpx, "Client", lambda **_: _GitHubClient())
    identity_client.put(
        "/api/v1/integrations/github", headers=headers, json={"username": "octocat"}
    )
    monkeypatch.setattr(
        evidence_api,
        "collect",
        lambda _username: (
            {"login": "octocat"},
            [
                {
                    "type": "github_repository",
                    "key": "repo:octocat/demo",
                    "payload": {},
                    "skills": [],
                }
            ],
            0,
        ),
    )
    assert (
        identity_client.post("/api/v1/integrations/github/sync", headers=headers).status_code == 200
    )
    identity_client.db.query(evidence_api.Integration).filter_by(
        provider="github"
    ).one().last_attempt_at = datetime.now(UTC) - timedelta(hours=1)
    identity_client.db.flush()
    monkeypatch.setattr(
        evidence_api,
        "collect",
        lambda _username: (_ for _ in ()).throw(evidence_api.GitHubFailure("github_unavailable")),
    )
    failed = identity_client.post("/api/v1/integrations/github/sync", headers=headers)
    assert failed.status_code == 502
    retained = identity_client.get("/api/v1/evidence?source=github", headers=headers).json()
    assert len(retained) == 2
    runs = identity_client.get("/api/v1/sync-runs", headers=headers).json()["items"]
    failed_run = next(run for run in runs if run["status"] == "failed")
    assert failed_run["safe_error_code"] == "github_unavailable"


def test_github_disconnect_preserves_or_removes_only_owned_data(
    identity_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(evidence_api.httpx, "Client", lambda **_: _GitHubClient())
    monkeypatch.setattr(
        evidence_api,
        "collect",
        lambda username: (
            {"login": username},
            [
                {
                    "type": "github_repository",
                    "key": f"repo:{username}/demo",
                    "payload": {},
                    "skills": [],
                }
            ],
            0,
        ),
    )
    owner = bearer(identity_client, subject="disconnect-owner")
    other = bearer(identity_client, subject="disconnect-other")
    for headers, username in ((owner, "octocat"), (other, "hubot")):
        identity_client.put(
            "/api/v1/integrations/github", headers=headers, json={"username": username}
        )
        assert (
            identity_client.post("/api/v1/integrations/github/sync", headers=headers).status_code
            == 200
        )
    assert identity_client.delete("/api/v1/integrations/github", headers=owner).status_code == 204
    assert len(identity_client.get("/api/v1/evidence?source=github", headers=owner).json()) == 2
    assert (
        identity_client.get("/api/v1/integrations", headers=owner).json()["items"][0]["status"]
        == "disconnected"
    )
    identity_client.put("/api/v1/integrations/github", headers=owner, json={"username": "octocat"})
    assert (
        identity_client.delete(
            "/api/v1/integrations/github?delete_data=true", headers=owner
        ).status_code
        == 204
    )
    assert identity_client.get("/api/v1/evidence?source=github", headers=owner).json() == []
    assert (
        len(identity_client.get("/api/v1/sync-runs?provider=github", headers=owner).json()["items"])
        == 1
    )
    assert len(identity_client.get("/api/v1/evidence?source=github", headers=other).json()) == 2


@pytest.mark.parametrize("username", ["-bad", "bad-", "has space", "a" * 40])
def test_github_username_validation(identity_client: TestClient, username: str):
    response = identity_client.put(
        "/api/v1/integrations/github",
        headers=bearer(identity_client),
        json={"username": username},
    )
    assert response.status_code == 422


def test_switching_github_accounts_invalidates_old_evidence_and_pending_runs(
    identity_client, monkeypatch
):
    headers = bearer(identity_client, subject="github-switch-owner")
    monkeypatch.setattr(evidence_api.httpx, "Client", lambda **_: _GitHubClient())
    url = "/api/v1/integrations/github"
    assert (
        identity_client.put(url, headers=headers, json={"username": "octocat"}).status_code == 200
    )
    monkeypatch.setattr(evidence_api, "collect", lambda username: ({"login": username}, [], 0))
    assert identity_client.post(f"{url}/sync", headers=headers).status_code == 200
    integration = identity_client.db.query(evidence_api.Integration).one()
    pending = evidence_api.SyncRun(
        integration_id=integration.id,
        user_id=integration.user_id,
        provider="github",
        status="running",
    )
    identity_client.db.add(pending)
    identity_client.db.flush()
    response = identity_client.put(url, headers=headers, json={"username": "hubot"})
    assert response.status_code == 200
    assert response.json()["last_success_at"] is None
    previous = identity_client.get("/api/v1/evidence?source=github", headers=headers).json()
    assert previous[0]["availability"] == "unavailable"
    assert previous[0]["provenance"]["username"] == "octocat"
    identity_client.db.refresh(pending)
    assert pending.status == "failed"
    assert pending.safe_error_code == "github_connection_changed"
