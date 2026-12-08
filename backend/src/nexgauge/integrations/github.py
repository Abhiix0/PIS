"""Bounded public GitHub collection with deterministic signal extraction."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
import yaml  # type: ignore[import-untyped]

from nexgauge.evidence.catalog import get_skills

MAX_RESPONSE_BYTES = 8 * 1024 * 1024
API = "https://api.github.com"
SIGNAL_RULES_VERSION = "github-tree-signals/1.0"
SIGNALS = {
    "repo_has_ci": (".github/workflows/", ".gitlab-ci.yml", ".circleci/config.yml"),
    "repo_has_tests": ("test/", "tests/", "__tests__/"),
    "repo_has_dockerfile": ("dockerfile",),
    "repo_has_migrations": ("migrations/", "alembic/versions/"),
}


@lru_cache(maxsize=1)
def get_signal_skill_map() -> tuple[str, dict[str, tuple[str, ...]]]:
    here = Path(__file__).resolve()
    roots = (here.parents[3], here.parents[4])
    path = next(
        (
            root / "content/rules/signal-map-1.0.yaml"
            for root in roots
            if (root / "content/rules/signal-map-1.0.yaml").is_file()
        ),
        None,
    )
    if path is None:
        raise RuntimeError("The GitHub signal-to-skill map is missing.")
    content = yaml.safe_load(path.read_text(encoding="utf-8"))
    signals = content.get("signals") if isinstance(content, dict) else None
    rules_version = content.get("rules_version") if isinstance(content, dict) else None
    valid_skills = {item["key"] for item in get_skills()}
    if (
        not isinstance(signals, dict)
        or not isinstance(rules_version, str)
        or content.get("version") != "1.0"
        or rules_version != SIGNAL_RULES_VERSION
    ):
        raise RuntimeError("The GitHub signal-to-skill map is invalid.")
    result: dict[str, tuple[str, ...]] = {}
    for key, values in signals.items():
        if (
            not isinstance(key, str)
            or not isinstance(values, list)
            or not values
            or any(not isinstance(value, str) or value not in valid_skills for value in values)
        ):
            raise RuntimeError("The GitHub signal-to-skill map contains an invalid entry.")
        result[key] = tuple(values)
    expected = set(SIGNALS) | {"repo_uses_language"}
    if set(result) != expected or len(result) != len(signals):
        raise RuntimeError("The GitHub signal-to-skill map has missing or unknown signals.")
    return rules_version, result


LANGUAGES = {
    "Python": "PF.core_constructs",
    "TypeScript": "PF.core_constructs",
    "JavaScript": "PF.core_constructs",
    "Java": "PF.core_constructs",
    "Go": "PF.core_constructs",
    "Rust": "PF.core_constructs",
    "C#": "PF.core_constructs",
    "C++": "PF.core_constructs",
}


def detected_signals(paths: list[str]) -> set[str]:
    """Detect repository artifact presence without inferring authorship or quality."""
    normalized = [path.replace("\\", "/").lower().strip("/") for path in paths]
    segments = [path.split("/") for path in normalized]
    filenames = [parts[-1] for parts in segments if parts]
    signals: set[str] = set()
    if any(
        path.startswith(".github/workflows/")
        and len(parts) > 2
        and parts[2].endswith((".yml", ".yaml"))
        for path, parts in zip(normalized, segments, strict=True)
    ) or any(path in {".gitlab-ci.yml", ".circleci/config.yml"} for path in normalized):
        signals.add("repo_has_ci")
    if any(
        any(segment in {"test", "tests", "__tests__", "spec"} for segment in parts)
        or filename.startswith("test_")
        or filename.endswith(
            ("_test.go", ".test.ts", ".test.tsx", ".test.js", ".spec.ts", ".spec.tsx", ".spec.js")
        )
        for parts, filename in zip(segments, filenames, strict=False)
    ):
        signals.add("repo_has_tests")
    if any(filename == "dockerfile" or filename.endswith(".dockerfile") for filename in filenames):
        signals.add("repo_has_dockerfile")
    if any(
        any(segment in {"migrations", "alembic"} for segment in parts)
        or "db" in parts
        and "migrate" in parts
        or filename == "schema.sql"
        for parts, filename in zip(segments, filenames, strict=False)
    ):
        signals.add("repo_has_migrations")
    return signals


class GitHubFailure(Exception):
    def __init__(self, code: str, retry_after: int | None = None):
        self.code, self.retry_after = code, retry_after


def _get(client: httpx.Client, url: str, deadline: float) -> httpx.Response:
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise GitHubFailure("github_unavailable")
        try:
            with client.stream(
                "GET",
                url,
                timeout=httpx.Timeout(
                    connect=min(3.0, remaining),
                    read=min(10.0, remaining),
                    write=min(3.0, remaining),
                    pool=min(3.0, remaining),
                ),
            ) as upstream:
                body = bytearray()
                if upstream.is_success:
                    for chunk in upstream.iter_bytes(chunk_size=65536):
                        if (
                            time.monotonic() >= deadline
                            or len(body) + len(chunk) > MAX_RESPONSE_BYTES
                        ):
                            raise GitHubFailure("github_unavailable")
                        body.extend(chunk)
                response = httpx.Response(
                    upstream.status_code,
                    headers={k: v for k, v in upstream.headers.items() if k != "content-encoding"},
                    content=bytes(body),
                )
        except httpx.TimeoutException:
            if attempt < 2:
                time.sleep(min(0.15 * (attempt + 1), max(0, deadline - time.monotonic())))
                continue
            raise GitHubFailure("github_unavailable") from None
        except httpx.RequestError:
            raise GitHubFailure("github_unavailable") from None
        if (
            response.status_code == 429
            or response.status_code == 403
            and response.headers.get("X-RateLimit-Remaining") == "0"
        ):
            retry_after = response.headers.get("Retry-After")
            reset = response.headers.get("X-RateLimit-Reset")
            seconds = int(retry_after) if retry_after and retry_after.isdigit() else None
            if seconds is None and reset and reset.isdigit():
                seconds = max(1, int(reset) - int(datetime.now(UTC).timestamp()))
            raise GitHubFailure("github_rate_limited", seconds)
        if response.status_code == 404:
            raise GitHubFailure("github_user_not_found")
        if response.status_code >= 500 and attempt < 2:
            time.sleep(min(0.15 * (attempt + 1), max(0, deadline - time.monotonic())))
            continue
        if not response.is_success:
            raise GitHubFailure("github_unavailable")
        try:
            response.json()
        except ValueError:
            raise GitHubFailure("github_malformed") from None
        return response
    raise GitHubFailure("github_unavailable")


def collect(username: str) -> tuple[dict[str, Any], list[dict[str, Any]], int]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "NexGauge/2.0"}
    deadline = time.monotonic() + 25.0
    rules_version, skill_map = get_signal_skill_map()
    with httpx.Client(
        timeout=httpx.Timeout(connect=3.0, read=10.0, write=3.0, pool=3.0),
        headers=headers,
        follow_redirects=False,
    ) as client:
        profile = _get(client, f"{API}/users/{username}", deadline).json()
        if not isinstance(profile, dict):
            raise GitHubFailure("github_malformed")
        repos: list[Any] = []
        pagination_limited = False
        for page in range(1, 6):
            try:
                repos_resp = _get(
                    client,
                    f"{API}/users/{username}/repos?type=owner&sort=pushed&per_page=100&page={page}",
                    deadline,
                )
            except GitHubFailure:
                if not repos:
                    raise
                pagination_limited = True
                break
            page_items = repos_resp.json()
            if not isinstance(page_items, list):
                raise GitHubFailure("github_malformed")
            repos.extend(page_items)
            owned_count = sum(isinstance(repo, dict) and not repo.get("fork") for repo in repos)
            if owned_count >= 8 or 'rel="next"' not in repos_resp.headers.get("Link", ""):
                break
            if page == 5:
                pagination_limited = True
        repo_evidence: list[dict[str, Any]] = []
        partial = pagination_limited
        owned = {
            repo["full_name"].casefold(): repo
            for repo in reversed(repos)
            if isinstance(repo, dict)
            and isinstance(repo.get("full_name"), str)
            and not repo.get("fork")
        }
        owned_repositories = list(reversed(owned.values()))[:8]
        for repo in owned_repositories:
            name, branch = repo.get("full_name"), repo.get("default_branch")
            if not isinstance(name, str) or not isinstance(branch, str):
                partial = True
                continue
            base = {
                "repository": name,
                "description": repo.get("description"),
                "language": repo.get("language"),
                "stars": repo.get("stargazers_count"),
                "forks": repo.get("forks_count"),
                "open_issues": repo.get("open_issues_count"),
                "created_at": repo.get("created_at"),
                "updated_at": repo.get("updated_at"),
                "pushed_at": repo.get("pushed_at"),
                "default_branch": branch,
                "is_fork": False,
                "archived": repo.get("archived"),
            }
            repo_evidence.append(
                {"type": "github_repository", "key": f"repo:{name}", "payload": base, "skills": []}
            )
            try:
                tree = _get(
                    client, f"{API}/repos/{name}/git/trees/{branch}?recursive=1", deadline
                ).json()
                entries = tree.get("tree") if isinstance(tree, dict) else None
                if not isinstance(entries, list):
                    raise GitHubFailure("github_malformed")
                if tree.get("truncated") is True:
                    partial = True
                paths = [
                    row.get("path", "").lower()
                    for row in entries
                    if isinstance(row, dict) and isinstance(row.get("path"), str)
                ]
                found = detected_signals(paths)
                for signal in SIGNALS:
                    if signal in found:
                        repo_evidence.append(
                            {
                                "type": signal,
                                "key": f"signal:{name}:{signal}",
                                "payload": {
                                    "repository": name,
                                    "observed": True,
                                    "rule_version": rules_version,
                                },
                                "skills": list(skill_map[signal]),
                            }
                        )
                languages = repo.get("language")
                if isinstance(languages, str) and languages in LANGUAGES:
                    repo_evidence.append(
                        {
                            "type": "repo_uses_language",
                            "key": f"language:{name}:{languages}",
                            "payload": {
                                "repository": name,
                                "language": languages,
                                "rule_version": rules_version,
                            },
                            "skills": list(skill_map["repo_uses_language"]),
                        }
                    )
            except GitHubFailure:
                partial = True
        return profile, repo_evidence, int(partial)
