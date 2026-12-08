"""Deterministic public GitHub collector tests using mocked HTTP responses."""

from __future__ import annotations

from contextlib import contextmanager

import httpx
import pytest

from nexgauge.integrations import github


class FakeClient:
    responder = None

    def __init__(self, **_kwargs):
        self.urls: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    @contextmanager
    def stream(self, _method: str, url: str, **_kwargs):
        self.urls.append(url)
        yield self.responder(url)


def response(url: str, payload, *, status: int = 200, headers: dict[str, str] | None = None):
    return httpx.Response(status, json=payload, headers=headers, request=httpx.Request("GET", url))


def test_collector_paginates_and_extracts_observed_signals(monkeypatch: pytest.MonkeyPatch):
    holder: dict[str, FakeClient] = {}

    def factory(**kwargs):
        client = FakeClient(**kwargs)
        holder["client"] = client
        return client

    def respond(url: str):
        if "/users/octocat" in url and "/repos" not in url:
            return response(url, {"login": "octocat", "public_repos": 2})
        if url.endswith("page=1"):
            return response(
                url,
                [{"full_name": "octocat/fork", "fork": True}],
                headers={"Link": '<https://api.github.com/users/octocat/repos?page=2>; rel="next"'},
            )
        if url.endswith("page=2"):
            return response(
                url,
                [
                    {
                        "full_name": "octocat/demo",
                        "fork": False,
                        "default_branch": "main",
                        "language": "Python",
                        "stargazers_count": 3,
                        "pushed_at": "2026-01-01T00:00:00Z",
                    }
                ],
            )
        return response(
            url,
            {
                "truncated": False,
                "tree": [
                    {"path": ".github/workflows/ci.yml"},
                    {"path": "tests/test_api.py"},
                    {"path": "Dockerfile"},
                    {"path": "alembic/versions/001.py"},
                    {"path": "src/app.py"},
                ],
            },
        )

    monkeypatch.setattr(github.httpx, "Client", factory)
    monkeypatch.setattr(FakeClient, "responder", staticmethod(respond))
    profile, items, partial = github.collect("octocat")
    assert profile["login"] == "octocat"
    assert partial == 0
    assert {item["type"] for item in items} == {
        "github_repository",
        "repo_has_ci",
        "repo_has_tests",
        "repo_has_dockerfile",
        "repo_has_migrations",
        "repo_uses_language",
    }
    assert "page=2" in holder["client"].urls[2]
    assert all(
        item["payload"].get("rule_version") == github.SIGNAL_RULES_VERSION
        for item in items
        if item["type"] != "github_repository"
    )


def test_rate_limit_preserves_retry_after(monkeypatch: pytest.MonkeyPatch):
    def respond(url: str):
        return response(
            url,
            {"message": "rate limited"},
            status=403,
            headers={"X-RateLimit-Remaining": "0", "Retry-After": "30"},
        )

    monkeypatch.setattr(github.httpx, "Client", lambda **_: FakeClient())
    monkeypatch.setattr(FakeClient, "responder", staticmethod(respond))
    with pytest.raises(github.GitHubFailure) as raised:
        github.collect("octocat")
    assert raised.value.code == "github_rate_limited"
    assert raised.value.retry_after == 30


def test_tree_failure_is_partial_and_keeps_repository_observation(monkeypatch: pytest.MonkeyPatch):
    def respond(url: str):
        if "/users/octocat" in url and "/repos" not in url:
            return response(url, {"login": "octocat"})
        if "/repos?" in url:
            return response(
                url, [{"full_name": "octocat/demo", "fork": False, "default_branch": "main"}]
            )
        return response(url, {"message": "unavailable"}, status=503)

    monkeypatch.setattr(github.httpx, "Client", lambda **_: FakeClient())
    monkeypatch.setattr(FakeClient, "responder", staticmethod(respond))
    _profile, items, partial = github.collect("octocat")
    assert partial == 1
    assert [item["type"] for item in items] == ["github_repository"]


def test_signal_detection_avoids_near_match_names():
    version, mapping = github.get_signal_skill_map()
    assert version == github.SIGNAL_RULES_VERSION
    assert mapping["repo_has_tests"] == ("SE.testing",)
    assert (
        github.detected_signals(["contest.py", "latest/config.txt", "Dockerfile.template"]) == set()
    )
    assert github.detected_signals(
        [".circleci/config.yml", "src/tests/test_api.py", "service.Dockerfile", "schema.sql"]
    ) == {"repo_has_ci", "repo_has_tests", "repo_has_dockerfile", "repo_has_migrations"}


def test_collector_rejects_oversized_response(monkeypatch):
    monkeypatch.setattr(github, "MAX_RESPONSE_BYTES", 8)
    monkeypatch.setattr(github.httpx, "Client", FakeClient)
    monkeypatch.setattr(
        FakeClient, "responder", staticmethod(lambda url: response(url, {"login": "octocat"}))
    )
    with pytest.raises(github.GitHubFailure):
        github.collect("octocat")
