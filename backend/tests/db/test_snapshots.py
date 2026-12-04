"""PostgreSQL snapshot persistence, immutability and authenticated ownership."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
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
from tests.db.conftest import TEST_DB_URL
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
    engine = create_engine(TEST_DB_URL, future=True)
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
