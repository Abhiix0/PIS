"""Authenticated assessment lifecycle coverage against PostgreSQL."""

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
from nexgauge.assessments.models import AssessmentItem
from nexgauge.core.db import get_session
from nexgauge.core.settings import Settings, get_settings
from nexgauge.identity import auth
from tests.db.conftest import get_test_db_url

ISSUER = "https://identity.example.test"
AUDIENCE = "nexgauge-desktop"


@pytest.fixture()
def assessment_client(monkeypatch: pytest.MonkeyPatch, apply_migrations) -> Iterator[TestClient]:
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class FakeJwks:
        @staticmethod
        def get_signing_key_from_jwt(_: str) -> SimpleNamespace:
            return SimpleNamespace(key=private.public_key())

    monkeypatch.setattr(auth, "_jwks_client", lambda _: FakeJwks())
    settings = Settings(
        app_env="test",
        auth_issuer=ISSUER,
        auth_audience=AUDIENCE,
        auth_jwks_url=f"{ISSUER}/jwks",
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
        client.db = session
        yield client
    session.close()
    outer.rollback()
    connection.close()
    engine.dispose()


def token(client: TestClient, subject: str) -> dict[str, str]:
    now = int(time.time())
    value = jwt.encode(
        {"iss": ISSUER, "sub": subject, "aud": AUDIENCE, "iat": now - 5, "exp": now + 300},
        client.private_key,
        algorithm="RS256",
    )
    return {"Authorization": f"Bearer {value}"}


def add_pf_bank(
    client: TestClient,
    *,
    review: str = "reviewed",
    version: str = "1.0",
    misallocated: bool = False,
) -> None:
    skills = ["PF.core_constructs", "PF.reading_debugging", "PF.modularity"]
    for skill in skills:
        for level in (1, 2):
            for index in range(3):
                client.db.add(
                    AssessmentItem(
                        item_key=f"test-{version}-{skill}-{level}-{index}",
                        bank_version=version,
                        module_key="PF",
                        skill_key=skill,
                        level=2
                        if misallocated and skill == skills[0] and level == 1 and index == 0
                        else level,
                        kind="single",
                        stem=f"Fixture item {skill} level {level} number {index}",
                        options=[
                            {"id": "a", "text": "First"},
                            {"id": "b", "text": "Second"},
                            {"id": "c", "text": "Third"},
                            {"id": "d", "text": "Fourth"},
                        ],
                        answer_key={"correct": "b"},
                        explanation="The second option is supported by the stated rule.",
                        status="active",
                        review=review,
                    )
                )
    client.db.flush()


def test_attempt_resumes_hides_keys_scores_once_and_enforces_owner_and_cooldown(assessment_client):
    owner = token(assessment_client, "assessment-owner")
    other = token(assessment_client, "assessment-other")
    add_pf_bank(assessment_client)
    profile = assessment_client.put(
        "/api/v1/me/profile",
        headers=owner,
        json={"display_name": "Assessment Student", "direction_key": "backend"},
    )
    assert profile.status_code == 200, profile.text

    modules = assessment_client.get("/api/v1/assessment-modules", headers=owner)
    assert modules.status_code == 200
    assert next(row for row in modules.json() if row["key"] == "PF")["available"] is True
    started = assessment_client.post("/api/v1/assessment-modules/PF/attempts", headers=owner)
    assert started.status_code == 201, started.text
    attempt = started.json()
    serialized = str(attempt).lower()
    assert len(attempt["items"]) == 18
    assert "answer_key" not in serialized and "explanation" not in serialized

    resumed = assessment_client.post("/api/v1/assessment-modules/PF/attempts", headers=owner)
    assert resumed.status_code == 200
    assert resumed.json()["id"] == attempt["id"]
    first = attempt["items"][0]
    saved = assessment_client.put(
        f"/api/v1/attempts/{attempt['id']}/responses/{first['id']}",
        headers=owner,
        json={"response": "b"},
    )
    assert saved.status_code == 200, saved.text
    assert "answer_key" not in str(saved.json()).lower()
    assert (
        assessment_client.get(f"/api/v1/attempts/{attempt['id']}", headers=other).status_code == 404
    )
    assert (
        assessment_client.post(
            f"/api/v1/attempts/{attempt['id']}/submit", headers=other
        ).status_code
        == 404
    )

    for item in attempt["items"]:
        response = assessment_client.put(
            f"/api/v1/attempts/{attempt['id']}/responses/{item['id']}",
            headers=owner,
            json={"response": "b"},
        )
        assert response.status_code == 200, response.text
    submitted = assessment_client.post(f"/api/v1/attempts/{attempt['id']}/submit", headers=owner)
    assert submitted.status_code == 200, submitted.text
    result = submitted.json()
    assert result["status"] == "submitted"
    assert all(row["level"] == 2 and row["result_status"] == "valid" for row in result["results"])
    assert all("explanation" in row for row in result["items"])
    evidence_count = client_evidence_count(assessment_client)
    assert evidence_count == 3
    repeated = assessment_client.post(f"/api/v1/attempts/{attempt['id']}/submit", headers=owner)
    assert repeated.status_code == 200
    assert client_evidence_count(assessment_client) == evidence_count
    snapshot = assessment_client.post("/api/v1/snapshots", headers=owner)
    assert snapshot.status_code == 201, snapshot.text
    finding = next(
        row for row in snapshot.json()["findings"] if row["skill_key"] == "PF.core_constructs"
    )
    assert finding["capability"] == "working"
    assert finding["evidence_status"] == "valid"
    assert any(ref["evidence_type"] == "assessment_result" for ref in finding["evidence_refs"])
    cooldown = assessment_client.post("/api/v1/assessment-modules/PF/attempts", headers=owner)
    assert cooldown.status_code == 409
    assert assessment_client.get("/api/v1/attempts", headers=owner).status_code == 200


def client_evidence_count(client: TestClient) -> int:
    from sqlalchemy import func, select

    from nexgauge.evidence.models import EvidenceItem

    return client.db.scalar(
        select(func.count())
        .select_from(EvidenceItem)
        .where(
            EvidenceItem.source == "assessment",
            EvidenceItem.evidence_type == "assessment_result",
        )
    )


def test_pending_bank_is_disabled_and_incomplete_answer_set_stays_insufficient(assessment_client):
    owner = token(assessment_client, "assessment-pending")
    add_pf_bank(assessment_client, review="pending", version="0.9")
    modules = assessment_client.get("/api/v1/assessment-modules", headers=owner)
    assert next(row for row in modules.json() if row["key"] == "PF")["available"] is False
    unavailable = assessment_client.post("/api/v1/assessment-modules/PF/attempts", headers=owner)
    assert unavailable.status_code == 409

    # A separately reviewed fixture bank becomes available; draft rows stay immutable.
    add_pf_bank(assessment_client, review="reviewed", version="1.0")
    started = assessment_client.post("/api/v1/assessment-modules/PF/attempts", headers=owner)
    assert started.status_code == 201, started.text
    attempt = started.json()
    first = attempt["items"][0]
    assert first["level"] == 1
    assert (
        assessment_client.put(
            f"/api/v1/attempts/{attempt['id']}/responses/{first['id']}",
            headers=owner,
            json={"response": "b"},
        ).status_code
        == 200
    )
    result = assessment_client.post(f"/api/v1/attempts/{attempt['id']}/submit", headers=owner)
    assert result.status_code == 200, result.text
    assert all(
        row["level"] is None and row["result_status"] == "insufficient"
        for row in result.json()["results"]
    )
    assert client_evidence_count(assessment_client) == 0


def test_module_with_misallocated_reviewed_items_is_unavailable(assessment_client):
    owner = token(assessment_client, "incomplete-bank")
    add_pf_bank(assessment_client, misallocated=True)
    modules = assessment_client.get("/api/v1/assessment-modules", headers=owner).json()
    pf = next(row for row in modules if row["key"] == "PF")
    assert pf["item_count"] == 18
    assert pf["available"] is False
    assert (
        assessment_client.post("/api/v1/assessment-modules/PF/attempts", headers=owner).status_code
        == 409
    )
