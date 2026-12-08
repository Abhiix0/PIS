"""PostgreSQL snapshot persistence, immutability and authenticated ownership."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from nexgauge.app.main import create_app
from nexgauge.core.db import get_session
from nexgauge.core.settings import Settings, get_settings
from nexgauge.evidence.models import EvidenceItem, EvidenceSkill
from nexgauge.identity import auth
from nexgauge.profiles.models import Profile
from nexgauge.snapshots.models import AssessmentSnapshot, Recommendation, RecommendationProgress
from tests.db.conftest import get_test_db_url
from tests.db.test_identity_profiles import bearer


@pytest.fixture()
def identity_client(monkeypatch: pytest.MonkeyPatch, apply_migrations) -> Iterator[TestClient]:
    from cryptography.hazmat.primitives.asymmetric import rsa

    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = private.public_key()

    class FakeJwks:
        @staticmethod
        def get_signing_key_from_jwt(_: str) -> SimpleNamespace:
            return SimpleNamespace(key=public)

    monkeypatch.setattr(auth, "_jwks_client", lambda _: FakeJwks())
    settings = Settings(
        app_env="test",
        auth_issuer="https://identity.example.test",
        auth_audience="nexgauge-desktop",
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


def test_snapshot_unknown_gap_idempotency_history_and_isolation(identity_client):
    owner = bearer(identity_client, subject="snapshot-owner")
    other = bearer(identity_client, subject="snapshot-other")
    first = identity_client.post("/api/v1/snapshots", headers=owner)
    assert first.status_code == 201, first.text
    assert first.json()["assessment_status"] == "insufficient_profile"
    assert first.json()["findings"] == []
    same = identity_client.post("/api/v1/snapshots", headers=owner)
    assert same.status_code == 200
    assert same.json()["id"] == first.json()["id"]
    snapshot_id = first.json()["id"]
    assert identity_client.get(f"/api/v1/snapshots/{snapshot_id}", headers=other).status_code == 404
    assert (
        identity_client.get("/api/v1/snapshots/latest", headers=owner).json()["id"] == snapshot_id
    )
    history = identity_client.get("/api/v1/snapshots?limit=1", headers=owner)
    assert history.status_code == 200 and len(history.json()["items"]) == 1
    assert identity_client.get("/api/v1/snapshots", headers={}).status_code == 401


def test_ready_snapshot_is_explainable_and_immutable(identity_client):
    owner = bearer(identity_client, subject="snapshot-ready-owner")
    profile = {
        "display_name": "Student",
        "institution": None,
        "degree_field": None,
        "graduation_year": None,
        "cgpa": 9.5,
        "direction_key": "backend",
    }
    assert identity_client.put("/api/v1/me/profile", headers=owner, json=profile).status_code == 200
    declared = identity_client.put(
        "/api/v1/me/declarations",
        headers=owner,
        json={
            "items": [
                {"skill_key": "BE.api_design", "level": "advanced"},
            ]
        },
    )
    assert declared.status_code == 200
    profile_row = identity_client.db.query(Profile).filter_by(display_name="Student").one()
    synthetic = EvidenceItem(
        user_id=profile_row.user_id,
        source="test_fixture",
        evidence_type="assessment_result",
        source_key="synthetic-fixture-assessment",
        strength_class="assessed",
        provenance={"synthetic": True},
        payload={"skill_key": "BE.api_design", "level": 2},
        availability="available",
        collected_at=datetime.now(UTC),
    )
    identity_client.db.add(synthetic)
    identity_client.db.flush()
    identity_client.db.add(EvidenceSkill(evidence_id=synthetic.id, skill_key="BE.api_design"))
    identity_client.db.flush()
    result = identity_client.post("/api/v1/snapshots", headers=owner)
    assert result.status_code == 201, result.text
    data = result.json()
    finding = next(row for row in data["findings"] if row["skill_key"] == "BE.api_design")
    assert finding["category"] == "declared_unverified"
    assert finding["gap_status"] == "unknown" and finding["gap_size"] is None
    assert finding["rule_ids"] == ["R2", "G3"]
    assert "declared" in finding["explanation"].lower()
    finding_route = identity_client.get(
        f"/api/v1/snapshots/{data['id']}/skills/BE.api_design", headers=owner
    )
    assert finding_route.status_code == 200
    assert finding_route.json()["evidence_refs"][0]["provenance"]
    assert (
        identity_client.get(
            f"/api/v1/snapshots/{data['id']}/skills/BE.api_design",
            headers=bearer(identity_client, subject="snapshot-stranger"),
        ).status_code
        == 404
    )
    assert all(ref["id"] != str(synthetic.id) for ref in finding["evidence_refs"])
    assert "synthetic-fixture-assessment" not in str(data)
    same_profile = {**profile, "display_name": "Renamed", "cgpa": 0.0}
    assert (
        identity_client.put("/api/v1/me/profile", headers=owner, json=same_profile).status_code
        == 200
    )
    unchanged = identity_client.post("/api/v1/snapshots", headers=owner)
    assert unchanged.status_code == 200
    assert unchanged.json()["id"] == data["id"]
    changed = identity_client.put(
        "/api/v1/me/declarations",
        headers=owner,
        json={"items": [{"skill_key": "BE.api_design", "level": "beginner"}]},
    )
    assert changed.status_code == 200
    next_snapshot = identity_client.post("/api/v1/snapshots", headers=owner)
    assert next_snapshot.status_code == 201
    assert next_snapshot.json()["id"] != data["id"]
    assert next_snapshot.json()["findings"] != data["findings"]
    older = identity_client.get(f"/api/v1/snapshots/{data['id']}", headers=owner)
    assert older.json()["findings"] == data["findings"]
    first_page = identity_client.get("/api/v1/snapshots?limit=1", headers=owner).json()
    assert first_page["items"][0]["id"] == next_snapshot.json()["id"]
    assert first_page["next_cursor"] == next_snapshot.json()["id"]
    second_page = identity_client.get(
        f"/api/v1/snapshots?limit=1&cursor={first_page['next_cursor']}", headers=owner
    ).json()
    assert second_page["items"][0]["id"] == data["id"]
    snapshot_row = identity_client.db.get(AssessmentSnapshot, data["id"])
    snapshot_row.findings = []
    with pytest.raises(DBAPIError):
        identity_client.db.flush()
    identity_client.db.rollback()


def test_recommendation_api_progress_ownership_and_snapshot_immutability(identity_client):
    owner = bearer(identity_client, subject="recommendation-owner")
    other = bearer(identity_client, subject="recommendation-other")
    profile = {
        "display_name": "Student",
        "institution": None,
        "degree_field": None,
        "graduation_year": None,
        "cgpa": None,
        "direction_key": "backend",
    }
    assert identity_client.put("/api/v1/me/profile", headers=owner, json=profile).status_code == 200
    snapshot = identity_client.post("/api/v1/snapshots", headers=owner)
    assert snapshot.status_code == 201, snapshot.text
    items = identity_client.get("/api/v1/recommendations", headers=owner)
    assert items.status_code == 200, items.text
    recommendations = items.json()["items"]
    assert recommendations
    assert sum(item["active"] for item in recommendations) <= 5
    selected = recommendations[0]
    path = f"/api/v1/recommendations/{selected['id']}/progress"
    assert identity_client.post(path, headers=other, json={"event": "started"}).status_code == 404
    started = identity_client.post(path, headers=owner, json={"event": "started"})
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "started"
    assert (
        identity_client.post(path, headers=owner, json={"event": "started"}).json()["progress"]
        == started.json()["progress"]
    )
    completed = identity_client.post(path, headers=owner, json={"event": "marked_done"})
    assert completed.status_code == 200 and completed.json()["status"] == "marked_done"
    assert (
        identity_client.post(path, headers=owner, json={"event": "auto_verified"}).status_code
        == 422
    )
    declaration = identity_client.put(
        "/api/v1/me/declarations",
        headers=owner,
        json={"items": [{"skill_key": "BE.api_design", "level": "beginner"}]},
    )
    assert declaration.status_code == 200
    later = identity_client.post("/api/v1/snapshots", headers=owner)
    assert later.status_code == 201, later.text
    comparison = identity_client.get(
        f"/api/v1/snapshots/compare?from={snapshot.json()['id']}&to={later.json()['id']}",
        headers=owner,
    )
    assert comparison.status_code == 200, comparison.text
    assert comparison.json()["comparable"] is True
    assert any(
        item["recommendation_id"] == selected["id"] and item["completion"] == "marked_done"
        for item in comparison.json()["completed_recommendations"]
    )
    assert (
        identity_client.get(
            f"/api/v1/snapshots/compare?from={snapshot.json()['id']}&to={later.json()['id']}",
            headers=other,
        ).status_code
        == 404
    )

    row = identity_client.db.get(Recommendation, selected["id"])
    progress = (
        identity_client.db.query(RecommendationProgress)
        .filter_by(recommendation_id=selected["id"])
        .all()
    )
    assert len(progress) == 2
    with pytest.raises(DBAPIError), identity_client.db.begin_nested():
        identity_client.db.execute(
            Recommendation.__table__.update()
            .where(Recommendation.id == row.id)
            .values(action="mutated")
        )


def test_privacy_export_consent_and_confirmed_deletion(identity_client):
    from nexgauge.audit.models import AuditEvent
    from nexgauge.evidence.models import EvidenceItem
    from nexgauge.identity.models import User

    owner = bearer(identity_client, subject="privacy-owner")
    other = bearer(identity_client, subject="privacy-other")
    assert identity_client.get("/api/v1/me/privacy", headers=owner).json() == {
        "research_consent": False
    }
    assert identity_client.put(
        "/api/v1/me/privacy", headers=owner, json={"research": True}
    ).json() == {"research_consent": True}
    assert identity_client.get("/api/v1/me/privacy", headers=other).json() == {
        "research_consent": False
    }
    profile = {
        "display_name": "Privacy Student",
        "institution": None,
        "degree_field": None,
        "graduation_year": None,
        "cgpa": None,
        "direction_key": "backend",
    }
    assert identity_client.put("/api/v1/me/profile", headers=owner, json=profile).status_code == 200
    snapshot = identity_client.post("/api/v1/snapshots", headers=owner)
    assert snapshot.status_code == 201
    user = identity_client.db.query(User).filter_by(auth_subject="privacy-owner").one()
    identity_client.db.add(
        EvidenceItem(
            user_id=user.id,
            source="github",
            evidence_type="repository",
            source_key="privacy-repo",
            strength_class="contextual",
            provenance={"source": "github"},
            payload={"name": "private export test"},
            availability="available",
        )
    )
    identity_client.db.flush()
    exported = identity_client.get("/api/v1/me/export", headers=owner)
    assert exported.status_code == 200
    assert exported.headers["cache-control"] == "no-store"
    assert exported.json()["profile"]["display_name"] == "Privacy Student"
    assert exported.json()["assessment_snapshots"][0]["id"] == snapshot.json()["id"]
    assert "answer_key" not in exported.text
    assert "private export test" in exported.text
    assert identity_client.get("/api/v1/me/export", headers=other).json()["evidence"] == []
    assert (
        identity_client.post(
            "/api/v1/me/data-requests/deletion?confirm=true",
            headers=owner,
            json={"confirmation": "delete"},
        ).status_code
        == 422
    )
    assert (
        identity_client.post(
            "/api/v1/me/data-requests/deletion?confirm=false",
            headers=owner,
            json={"confirmation": "DELETE"},
        ).status_code
        == 422
    )
    deleted = identity_client.post(
        "/api/v1/me/data-requests/deletion?confirm=true",
        headers=owner,
        json={"confirmation": "DELETE"},
    )
    assert deleted.status_code == 204, deleted.text
    tombstone = identity_client.db.query(User).filter_by(auth_subject="privacy-owner").one()
    assert tombstone.status == "deleted" and tombstone.email is None
    assert identity_client.db.get(Profile, user.id) is None
    assert identity_client.db.query(EvidenceItem).filter_by(user_id=user.id).count() == 0
    assert identity_client.db.get(AssessmentSnapshot, snapshot.json()["id"]) is None
    audit = identity_client.db.query(AuditEvent).filter_by(actor_user_id=user.id).all()
    assert {row.action for row in audit} >= {"consent.research_granted", "account.deleted"}
    assert all(row.target_type in {"research_consent", "account"} for row in audit)
    assert identity_client.get("/api/v1/me", headers=owner).status_code == 403


def test_signed_token_release_journey_through_export_and_deletion(identity_client, monkeypatch):
    """Exercise the owned account journey with deterministic provider responses."""
    from nexgauge.app import evidence as evidence_api
    from nexgauge.app import projects as projects_api
    from tests.db.test_assessments import add_pf_bank
    from tests.db.test_evidence import _GitHubClient

    owner = bearer(identity_client, subject="release-journey-owner")
    stranger = bearer(identity_client, subject="release-journey-stranger")
    monkeypatch.setattr(evidence_api.httpx, "Client", lambda **_: _GitHubClient())
    monkeypatch.setattr(
        evidence_api,
        "collect",
        lambda username: (
            {"login": username, "public_repos": 1},
            [
                {
                    "type": "github_repository",
                    "key": "repo:octocat/service",
                    "payload": {"name": "service", "language": "Python"},
                    "skills": ["BE.api_design"],
                }
            ],
            0,
        ),
    )

    profile = identity_client.put(
        "/api/v1/me/profile",
        headers=owner,
        json={"display_name": "Release Journey Student", "direction_key": "backend"},
    )
    assert profile.status_code == 200, profile.text
    onboarding = identity_client.post("/api/v1/me/onboarding/complete", headers=owner)
    assert onboarding.status_code == 200 and onboarding.json()["onboarding_complete"]

    connected = identity_client.put(
        "/api/v1/integrations/github", headers=owner, json={"username": "octocat"}
    )
    assert connected.status_code == 200, connected.text
    synced = identity_client.post("/api/v1/integrations/github/sync", headers=owner)
    assert synced.status_code == 200, synced.text
    declared = identity_client.put(
        "/api/v1/me/declarations",
        headers=owner,
        json={"items": [{"skill_key": "BE.api_design", "level": "intermediate"}]},
    )
    assert declared.status_code == 200, declared.text

    project = identity_client.post(
        "/api/v1/projects",
        headers=owner,
        json={
            "title": "API service",
            "description": "Small backend service.",
            "reference": "https://github.com/octocat/service",
            "skill_keys": ["BE.api_design"],
            "contributions": "I implemented the route layer.",
        },
    )
    assert project.status_code == 201, project.text
    claims = identity_client.put(
        f"/api/v1/projects/{project.json()['id']}/claims",
        headers=owner,
        json={"items": [{"criterion_key": "PRJ-API-2", "pointer_path": "src/routes.py"}]},
    )
    assert claims.status_code == 200, claims.text

    class JourneyVerifier:
        def verify(self, owner_name, repo_name, connected_username, project_claims):
            assert (owner_name, repo_name, connected_username) == ("octocat", "service", "octocat")
            assert project_claims["PRJ-API-2"]["pointer_path"] == "src/routes.py"
            return {
                "repository": "octocat/service",
                "pinned_sha": "b" * 40,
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
                        "detail": {"route_shapes": 2},
                    }
                ],
            }

        @staticmethod
        def close():
            return None

    monkeypatch.setattr(projects_api, "PublicGitHubVerifier", JourneyVerifier)
    verified = identity_client.post(
        f"/api/v1/projects/{project.json()['id']}/evaluate", headers=owner
    )
    assert verified.status_code == 200, verified.text

    add_pf_bank(identity_client)
    attempt = identity_client.post("/api/v1/assessment-modules/PF/attempts", headers=owner)
    assert attempt.status_code == 201, attempt.text
    attempt_id = attempt.json()["id"]
    assert (
        identity_client.get(f"/api/v1/attempts/{attempt_id}", headers=stranger).status_code == 404
    )
    for item in attempt.json()["items"]:
        answer = identity_client.put(
            f"/api/v1/attempts/{attempt_id}/responses/{item['id']}",
            headers=owner,
            json={"response": "b"},
        )
        assert answer.status_code == 200, answer.text
    result = identity_client.post(f"/api/v1/attempts/{attempt_id}/submit", headers=owner)
    assert result.status_code == 200, result.text
    assert all(row["level"] == 2 for row in result.json()["results"])

    snapshot = identity_client.post("/api/v1/snapshots", headers=owner)
    assert snapshot.status_code == 201, snapshot.text
    recommendations = identity_client.get(
        f"/api/v1/recommendations?snapshot={snapshot.json()['id']}", headers=owner
    )
    assert recommendations.status_code == 200 and recommendations.json()["items"]
    selected = recommendations.json()["items"][0]
    progress = identity_client.post(
        f"/api/v1/recommendations/{selected['id']}/progress",
        headers=owner,
        json={"event": "started", "note": "Begin with the API walkthrough."},
    )
    assert progress.status_code == 200, progress.text
    completion = identity_client.post(
        f"/api/v1/recommendations/{selected['id']}/progress",
        headers=owner,
        json={"event": "marked_done"},
    )
    assert completion.status_code == 200 and completion.json()["status"] == "marked_done"
    assert identity_client.get("/api/v1/recommendations", headers=stranger).status_code == 404

    changed = identity_client.put(
        "/api/v1/me/declarations",
        headers=owner,
        json={"items": [{"skill_key": "BE.api_design", "level": "advanced"}]},
    )
    assert changed.status_code == 200
    later = identity_client.post("/api/v1/snapshots", headers=owner)
    assert later.status_code == 201, later.text
    compared = identity_client.get(
        f"/api/v1/snapshots/compare?from={snapshot.json()['id']}&to={later.json()['id']}",
        headers=owner,
    )
    assert compared.status_code == 200 and compared.json()["comparable"]

    assert any(
        row["skill_key"] == "BE.api_design" and row["label"] == "status_changed"
        for row in compared.json()["skills"]
    )
    assert any(
        row["recommendation_id"] == selected["id"]
        for row in compared.json()["completed_recommendations"]
    )
    identity_client.db.expire_all()
    assert identity_client.get("/api/v1/me", headers=owner).json()["onboarding_complete"]
    assert (
        identity_client.get(f"/api/v1/attempts/{attempt_id}", headers=owner).json()["status"]
        == "submitted"
    )
    assert (
        identity_client.get("/api/v1/snapshots/latest", headers=owner).json()["id"]
        == later.json()["id"]
    )

    exported = identity_client.get("/api/v1/me/export", headers=owner)
    assert exported.status_code == 200
    assert "Release Journey Student" in exported.text
    assert "octocat" in exported.text
    assert "API service" in exported.text
    assert "answer_key" not in exported.text

    deleted = identity_client.post(
        "/api/v1/me/data-requests/deletion?confirm=true",
        headers=owner,
        json={"confirmation": "DELETE"},
    )
    assert deleted.status_code == 204, deleted.text
    assert identity_client.get("/api/v1/me", headers=owner).status_code == 403
    assert identity_client.get(f"/api/v1/attempts/{attempt_id}", headers=owner).status_code == 403
    assert identity_client.get("/api/v1/me", headers=stranger).status_code == 200


def test_freshness_boundary_creates_new_snapshot_without_rewriting_history(
    identity_client, monkeypatch
):
    from nexgauge.snapshots import service

    owner = bearer(identity_client, subject="snapshot-freshness")
    profile = {"display_name": "Freshness Student", "direction_key": "backend"}
    assert identity_client.put("/api/v1/me/profile", headers=owner, json=profile).status_code == 200
    user = identity_client.db.query(Profile).filter_by(display_name="Freshness Student").one()
    now = datetime.now(UTC)
    expires = now + timedelta(days=1)
    observation = EvidenceItem(
        user_id=user.user_id,
        source="assessment",
        evidence_type="assessment_result",
        source_key="test:measured-zero",
        strength_class="assessed",
        payload={"level": 0},
        provenance={},
        availability="available",
        collected_at=now,
        fresh_until=expires,
    )
    identity_client.db.add(observation)
    identity_client.db.flush()
    identity_client.db.add(EvidenceSkill(evidence_id=observation.id, skill_key="BE.api_design"))
    identity_client.db.flush()
    path = "/api/v1/snapshots"
    initial = identity_client.post(path, headers=owner).json()
    initial_finding = next(
        row for row in initial["findings"] if row["skill_key"] == "BE.api_design"
    )
    assert initial_finding["gap_status"] == "gap"

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return expires + timedelta(seconds=1)

    monkeypatch.setattr(service, "datetime", Clock)
    changed = identity_client.post(path, headers=owner)
    assert changed.status_code == 201
    latest = changed.json()
    assert latest["id"] != initial["id"]
    finding = next(row for row in latest["findings"] if row["skill_key"] == "BE.api_design")
    assert finding["evidence_status"] == "stale"
    assert finding["gap_status"] == "unreliable"
    assert identity_client.post(path, headers=owner).json()["id"] == latest["id"]
    assert identity_client.get(f"{path}/{initial['id']}", headers=owner).json() == initial


def test_direction_change_discloses_comparison_limit_and_retains_prior_snapshot(identity_client):
    owner = bearer(identity_client, subject="direction-history")
    profile = {"display_name": "Direction Student", "direction_key": "backend"}
    assert identity_client.put("/api/v1/me/profile", headers=owner, json=profile).status_code == 200
    first = identity_client.post("/api/v1/snapshots", headers=owner).json()
    profile["direction_key"] = "general_software"
    assert identity_client.put("/api/v1/me/profile", headers=owner, json=profile).status_code == 200
    second = identity_client.post("/api/v1/snapshots", headers=owner).json()
    compared = identity_client.get(
        f"/api/v1/snapshots/compare?from={first['id']}&to={second['id']}", headers=owner
    )
    assert compared.status_code == 200
    assert compared.json()["comparable"] is False
    assert all(row["label"] == "not_comparable" for row in compared.json()["skills"])
    assert identity_client.get(f"/api/v1/snapshots/{first['id']}", headers=owner).json() == first
