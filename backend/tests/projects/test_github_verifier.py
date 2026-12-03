"""Public repository verification remains bounded and pinned to a commit."""

from __future__ import annotations

import base64
from typing import Any

from nexgauge.projects.github_verifier import PublicGitHubVerifier, parse_github_reference


def test_repository_reference_accepts_only_a_single_public_github_path():
    assert parse_github_reference("https://github.com/owner/repo.git") == ("owner", "repo")
    invalid = (
        "http://github.com/owner/repo",
        "https://github.com.attacker.test/owner/repo",
        "https://user@github.com/owner/repo",
        "https://github.com/owner/repo?redirect=https://elsewhere.test",
        "https://github.com/owner/repo/tree/main",
        "https://github.com/owner/../repo",
    )
    for value in invalid:
        try:
            parse_github_reference(value)
        except ValueError:
            continue
        raise AssertionError(f"unsafe repository reference was accepted: {value}")


def test_owner_mismatch_emits_no_verifiable_criteria(monkeypatch):
    verifier = PublicGitHubVerifier()
    calls: list[tuple[str, dict[str, Any] | None]] = []

    def get(path: str, *, params=None, allow_404=False):
        calls.append((path, params))
        if path == "repos/alice/project":
            return (
                {
                    "owner": {"login": "someone-else"},
                    "default_branch": "main",
                    "full_name": "someone-else/project",
                    "private": False,
                    "archived": False,
                },
                {},
            )
        if path == "repos/alice/project/commits":
            return ([{"sha": "a" * 40}], {})
        raise AssertionError(f"verification unexpectedly requested {path}")

    monkeypatch.setattr(verifier, "_get", get)
    try:
        result = verifier.verify("alice", "project", "octocat", {})
    finally:
        verifier.close()

    assert result["status"] == "unverifiable_ownership"
    assert result["pinned_sha"] == "a" * 40
    assert result["owner_verified"] is False
    assert all(item["outcome"] == "unverifiable_ownership" for item in result["results"])
    assert [path for path, _ in calls] == [
        "repos/alice/project",
        "repos/alice/project/commits",
    ]


def test_truncated_tree_is_unknown_and_all_file_queries_use_the_pinned_sha(monkeypatch):
    verifier = PublicGitHubVerifier()
    calls: list[tuple[str, dict[str, Any] | None]] = []
    sha = "b" * 40

    def get(path: str, *, params=None, allow_404=False):
        calls.append((path, params))
        if path == "repos/octocat/demo":
            return (
                {
                    "owner": {"login": "octocat"},
                    "default_branch": "main",
                    "full_name": "octocat/demo",
                    "private": False,
                    "archived": False,
                },
                {},
            )
        if path == "repos/octocat/demo/commits":
            return ([{"sha": sha}], {})
        if path == f"repos/octocat/demo/git/trees/{sha}":
            return ({"tree": [], "truncated": True}, {})
        raise AssertionError(f"verification queried unexpected content path {path}")

    monkeypatch.setattr(verifier, "_get", get)
    try:
        result = verifier.verify("octocat", "demo", "octocat", {})
    finally:
        verifier.close()

    assert result["status"] == "succeeded"
    assert {item["outcome"] for item in result["results"]} == {"unavailable"}
    tree_request = next(path for path, _ in calls if "/git/trees/" in path)
    assert tree_request.endswith(sha)
    assert len(calls) == 3


def test_successful_rubric_checks_read_files_only_at_the_resolved_commit(monkeypatch):
    verifier = PublicGitHubVerifier()
    sha = "c" * 40
    calls: list[tuple[str, dict[str, Any] | None]] = []
    files = {
        ".github/workflows/ci.yml": "steps:\n  - run: pytest -q\n",
        "tests/test_api.py": (
            "def test_one():\n    pass\ndef test_two():\n    pass\ndef test_three():\n    pass\n"
        ),
        "models/schema.py": (
            "CREATE TABLE first (id int); CREATE TABLE second (id int); "
            "FOREIGN KEY (id) REFERENCES first(id)"
        ),
        "db/transaction.py": "with session.begin():\n    pass\n",
        "src/routes.py": '@router.get("/one")\n@router.post("/two")\n@router.delete("/three")\n',
    }

    def response_for_file(path: str) -> dict[str, Any]:
        content = files[path].encode("utf-8")
        return {
            "encoding": "base64",
            "size": len(content),
            "content": base64.b64encode(content).decode("ascii"),
        }

    def get(path: str, *, params=None, allow_404=False):
        calls.append((path, params))
        if path == "repos/octocat/demo":
            return (
                {
                    "owner": {"login": "octocat"},
                    "default_branch": "main",
                    "full_name": "octocat/demo",
                    "private": False,
                    "archived": False,
                },
                {},
            )
        if path == "repos/octocat/demo/commits":
            if params and params.get("author") == "octocat":
                return ([{"author": {"login": "octocat"}} for _ in range(10)], {})
            return ([{"sha": sha}], {})
        if path == f"repos/octocat/demo/git/trees/{sha}":
            return (
                {
                    "truncated": False,
                    "tree": [
                        {"path": ".github/workflows/ci.yml"},
                        {"path": "Dockerfile"},
                    ],
                },
                {},
            )
        if path == "repos/octocat/demo/pulls":
            return (
                [{"merged_at": "2026-01-01", "base": {"ref": "main"}, "head": {"ref": "feature"}}],
                {},
            )
        if path == "repos/octocat/demo/actions/runs":
            return (
                {
                    "workflow_runs": [
                        {"status": "completed", "head_branch": "main", "conclusion": "success"}
                    ]
                },
                {},
            )
        if "/contents/" in path:
            repository_path = path.split("/contents/", 1)[1]
            return response_for_file(repository_path), {}
        raise AssertionError(f"unexpected public API request: {path}")

    monkeypatch.setattr(verifier, "_get", get)
    try:
        result = verifier.verify(
            "octocat",
            "demo",
            "octocat",
            {
                "PRJ-TEST-2": {"pointer_path": "tests/test_api.py"},
                "PRJ-DB-2": {"pointer_path": "models/schema.py"},
                "PRJ-TXN-2": {"pointer_path": "db/transaction.py"},
                "PRJ-API-2": {"pointer_path": "src/routes.py"},
            },
        )
    finally:
        verifier.close()

    assert result["status"] == "succeeded"
    assert result["pinned_sha"] == sha
    assert {row["outcome"] for row in result["results"]} == {"verified"}
    content_requests = [(path, params) for path, params in calls if "/contents/" in path]
    assert len(content_requests) == 5
    assert all(params == {"ref": sha} for _, params in content_requests)
