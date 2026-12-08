"""Bounded, read-only verification of public GitHub repositories at a pinned commit."""

from __future__ import annotations

import base64
import json
import re
import time
from dataclasses import dataclass
from typing import Any, cast
from urllib.parse import quote

import httpx

from nexgauge.projects.rubric import criterion_map

GITHUB_API = "https://api.github.com"
OVERALL_TIMEOUT_SECONDS = 25.0
MAX_API_BODY_BYTES = 1_048_576
MAX_FILE_BYTES = 65_536
MAX_WORKFLOWS = 8

TEST_CASE_PATTERNS = (
    re.compile(r"^\s*def\s+test_[A-Za-z0-9_]+\s*\(", re.MULTILINE),
    re.compile(r"^\s*func\s+Test[A-Z][A-Za-z0-9_]*\s*\(", re.MULTILINE),
    re.compile(r"^\s*(?:it|test)\s*\(", re.MULTILINE),
    re.compile(r"^\s*#\[test\]", re.MULTILINE),
    re.compile(r"^\s*@Test\b", re.MULTILINE),
)
TABLE_PATTERNS = (
    re.compile(r"\bCREATE\s+TABLE\b", re.IGNORECASE),
    re.compile(r"^\s*class\s+\w+\([^\n]*(?:Base|Model)[^\n]*\):", re.MULTILINE),
    re.compile(r"__tablename__\s*=\s*[\"']", re.MULTILINE),
)
FOREIGN_KEY_PATTERN = re.compile(
    r"\bFOREIGN\s+KEY\b|ForeignKey\s*\(|foreign_key\s*=|REFERENCES\s+\w+",
    re.IGNORECASE,
)
TRANSACTION_PATTERN = re.compile(
    r"\b(?:BEGIN|COMMIT|ROLLBACK)\b|\bsession\.begin\b|\btransaction\.begin\b|@Transactional",
    re.IGNORECASE,
)
API_ROUTE_PATTERN = re.compile(
    r"@(?:app|router)\.(?:get|post|put|patch|delete)\s*\(|"
    r"@(?:app|router)\.route\s*\(|"
    r"@(?:Get|Post|Put|Patch|Delete)Mapping\b|"
    r"\bapp\.(?:get|post|put|patch|delete)\s*\(",
    re.IGNORECASE,
)
TEST_COMMAND_PATTERN = re.compile(
    r"\bpytest\b|\bvitest\b|\bnpm\s+(?:run\s+)?test\b|\bcargo\s+test\b|"
    r"\bgo\s+test\b|\bmvn\s+test\b|\bgradle\s+test\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ProjectCheckFailure(Exception):
    code: str


class PublicGitHubVerifier:
    def __init__(self) -> None:
        self.deadline = time.monotonic() + OVERALL_TIMEOUT_SECONDS
        self.client = httpx.Client(
            headers={"Accept": "application/vnd.github+json", "User-Agent": "NexGauge/2.0"},
            timeout=httpx.Timeout(connect=3.0, read=8.0, write=3.0, pool=3.0),
            follow_redirects=False,
        )

    def close(self) -> None:
        self.client.close()

    def _get(
        self,
        path: str,
        *,
        params: dict[str, str | int] | None = None,
        allow_404: bool = False,
    ) -> tuple[Any | None, dict[str, str]]:
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise ProjectCheckFailure("github_timeout")
        url = f"{GITHUB_API}/{path.lstrip('/')}"
        try:
            with self.client.stream("GET", url, params=params, timeout=remaining) as response:
                headers = dict(response.headers)
                if response.status_code == 404 and allow_404:
                    return None, headers
                if response.status_code == 429 or (
                    response.status_code == 403
                    and response.headers.get("X-RateLimit-Remaining") == "0"
                ):
                    raise ProjectCheckFailure("github_rate_limited")
                if response.status_code == 404:
                    raise ProjectCheckFailure("github_repository_unavailable")
                if not response.is_success:
                    raise ProjectCheckFailure("github_unavailable")
                body = bytearray()
                for chunk in response.iter_bytes():
                    if time.monotonic() >= self.deadline:
                        raise ProjectCheckFailure("github_timeout")
                    if len(body) + len(chunk) > MAX_API_BODY_BYTES:
                        raise ProjectCheckFailure("github_response_too_large")
                    body.extend(chunk)
        except ProjectCheckFailure:
            raise
        except httpx.TimeoutException:
            raise ProjectCheckFailure("github_timeout") from None
        except httpx.RequestError:
            raise ProjectCheckFailure("github_unavailable") from None
        try:
            return json.loads(body), headers
        except (ValueError, UnicodeDecodeError):
            raise ProjectCheckFailure("github_malformed") from None

    def _file(self, owner: str, repo: str, path: str, sha: str) -> str | None:
        encoded = quote(path, safe="/")
        value, _ = self._get(
            f"repos/{owner}/{repo}/contents/{encoded}",
            params={"ref": sha},
            allow_404=True,
        )
        if value is None:
            return None
        if not isinstance(value, dict) or value.get("encoding") != "base64":
            raise ProjectCheckFailure("github_malformed")
        size = value.get("size")
        content = value.get("content")
        if not isinstance(size, int) or size < 0 or size > MAX_FILE_BYTES:
            raise ProjectCheckFailure("github_file_too_large")
        if not isinstance(content, str):
            raise ProjectCheckFailure("github_malformed")
        try:
            raw = base64.b64decode(content, validate=False)
            if len(raw) > MAX_FILE_BYTES:
                raise ProjectCheckFailure("github_file_too_large")
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ProjectCheckFailure("github_binary_file") from None

    def _latest_completed_run(self, owner: str, repo: str, branch: str) -> dict[str, Any] | None:
        value, _ = self._get(
            f"repos/{owner}/{repo}/actions/runs",
            params={"branch": branch, "per_page": 20},
        )
        runs = value.get("workflow_runs") if isinstance(value, dict) else None
        if not isinstance(runs, list):
            raise ProjectCheckFailure("github_malformed")
        completed = [
            run
            for run in runs
            if isinstance(run, dict)
            and run.get("status") == "completed"
            and run.get("head_branch") == branch
        ]
        completed.sort(key=lambda run: str(run.get("created_at", "")), reverse=True)
        return completed[0] if completed else None

    def verify(
        self,
        owner: str,
        repo: str,
        connected_username: str,
        claims: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        rubric = criterion_map()
        repo_data, _ = self._get(f"repos/{owner}/{repo}")
        if not isinstance(repo_data, dict):
            raise ProjectCheckFailure("github_malformed")
        if repo_data.get("private") is True or repo_data.get("archived") is True:
            raise ProjectCheckFailure("github_repository_unavailable")
        actual_owner = (
            repo_data.get("owner", {}).get("login")
            if isinstance(repo_data.get("owner"), dict)
            else None
        )
        default_branch = repo_data.get("default_branch")
        full_name = repo_data.get("full_name")
        if not all(
            isinstance(value, str) and value for value in (actual_owner, default_branch, full_name)
        ):
            raise ProjectCheckFailure("github_malformed")
        actual_owner = cast(str, actual_owner)
        default_branch = cast(str, default_branch)
        full_name = cast(str, full_name)
        owner_verified = actual_owner.casefold() == connected_username.casefold()
        commit_ref, _ = self._get(
            f"repos/{owner}/{repo}/commits",
            params={"sha": default_branch, "per_page": 1},
        )
        if not isinstance(commit_ref, list) or not commit_ref:
            raise ProjectCheckFailure("github_malformed")
        commit = commit_ref[0]
        sha = commit.get("sha") if isinstance(commit, dict) else None
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
            raise ProjectCheckFailure("github_malformed")

        criteria = list(rubric.values())
        if not owner_verified:
            return {
                "repository": full_name,
                "pinned_sha": sha,
                "owner_verified": False,
                "status": "unverifiable_ownership",
                "safe_error_code": "github_owner_mismatch",
                "results": [
                    {
                        "criterion_key": row["key"],
                        "skill_key": row["skill_key"],
                        "level": row["level"],
                        "method": row["method"],
                        "outcome": "unverifiable_ownership",
                        "detail": {
                            "limitation": "Repository owner does not match the connected username."
                        },
                    }
                    for row in criteria
                ],
            }

        try:
            tree, _ = self._get(f"repos/{owner}/{repo}/git/trees/{sha}", params={"recursive": 1})
            if not isinstance(tree, dict) or not isinstance(tree.get("tree"), list):
                raise ProjectCheckFailure("github_malformed")
            paths = [
                entry["path"]
                for entry in tree["tree"]
                if isinstance(entry, dict) and isinstance(entry.get("path"), str)
            ]
            truncated = tree.get("truncated") is True
            result_by_key: dict[str, dict[str, Any]] = {}
            workflows = sorted(
                path
                for path in paths
                if path.startswith(".github/workflows/")
                and path.lower().endswith((".yml", ".yaml"))
            )
            dockerfile = any(
                path.rsplit("/", 1)[-1].lower() == "dockerfile"
                or path.rsplit("/", 1)[-1].lower().endswith(".dockerfile")
                for path in paths
            )

            def put(key: str, outcome: str, detail: dict[str, Any]) -> None:
                row = rubric[key]
                result_by_key[key] = {
                    "criterion_key": key,
                    "skill_key": row["skill_key"],
                    "level": row["level"],
                    "method": row["method"],
                    "outcome": outcome,
                    "detail": detail,
                }

            if truncated:
                for key in rubric:
                    put(
                        key,
                        "unavailable",
                        {"limitation": "Git tree was truncated; absence is unknown."},
                    )
            else:
                commit_rows, commit_headers = self._get(
                    f"repos/{owner}/{repo}/commits",
                    params={"sha": sha, "author": connected_username, "per_page": 11},
                )
                if not isinstance(commit_rows, list):
                    raise ProjectCheckFailure("github_malformed")
                authored = [
                    row
                    for row in commit_rows
                    if isinstance(row, dict)
                    and isinstance(row.get("author"), dict)
                    and str(row["author"].get("login", "")).casefold()
                    == connected_username.casefold()
                ]
                put(
                    "PRJ-VC-2",
                    "verified" if len(authored) >= 10 else "not_met",
                    {
                        "owner_commit_count_observed": min(len(authored), 10),
                        "minimum": 10,
                        "pinned_sha": sha,
                    },
                )
                pulls, pull_headers = self._get(
                    f"repos/{owner}/{repo}/pulls", params={"state": "closed", "per_page": 100}
                )
                if not isinstance(pulls, list):
                    raise ProjectCheckFailure("github_malformed")
                matching_pr = any(
                    isinstance(pr, dict)
                    and pr.get("merged_at") is not None
                    and isinstance(pr.get("base"), dict)
                    and isinstance(pr.get("head"), dict)
                    and pr["base"].get("ref") == default_branch
                    and pr["head"].get("ref") != default_branch
                    for pr in pulls
                )
                more_pulls = 'rel="next"' in pull_headers.get("Link", "")
                put(
                    "PRJ-VC-3",
                    "verified" if matching_pr else "unavailable" if more_pulls else "not_met",
                    {
                        "merged_from_non_default_branch": matching_pr,
                        "default_branch": default_branch,
                    },
                )
                workflow_exists = bool(workflows)
                put(
                    "PRJ-CI-2",
                    "verified" if workflow_exists else "not_met",
                    {"workflow_count": len(workflows)},
                )
                latest_run = self._latest_completed_run(owner, repo, default_branch)
                run_success = latest_run is not None and latest_run.get("conclusion") == "success"
                put(
                    "PRJ-CI-3",
                    "verified" if run_success and dockerfile else "not_met",
                    {
                        "latest_completed_run_succeeded": bool(run_success),
                        "dockerfile_present": dockerfile,
                    },
                )
                workflow_texts: list[str] = []
                for workflow in workflows[:MAX_WORKFLOWS]:
                    content = self._file(owner, repo, workflow, sha)
                    if content is not None:
                        workflow_texts.append(content)
                has_test_command = any(TEST_COMMAND_PATTERN.search(text) for text in workflow_texts)
                put(
                    "PRJ-TEST-3",
                    "verified" if has_test_command and run_success else "not_met",
                    {
                        "workflow_test_command_present": bool(has_test_command),
                        "latest_completed_run_succeeded": bool(run_success),
                    },
                )
                claims_by_key = claims
                for key in ("PRJ-TEST-2", "PRJ-DB-2", "PRJ-TXN-2", "PRJ-API-2"):
                    claim = claims_by_key.get(key)
                    if not claim or not claim.get("pointer_path"):
                        put(key, "not_provided", {"pointer_required": True})
                        continue
                    path = str(claim["pointer_path"])
                    content = self._file(owner, repo, path, sha)
                    if content is None:
                        put(key, "not_met", {"pointer_exists": False, "pointer_path": path})
                        continue
                    lines = content.splitlines()
                    start = claim.get("start_line")
                    end = claim.get("end_line")
                    detail: dict[str, Any]
                    if start is not None and end is not None:
                        if not isinstance(start, int) or not isinstance(end, int):
                            put(
                                key, "not_met", {"pointer_exists": True, "line_range_exists": False}
                            )
                            continue
                        if start > len(lines) or end > len(lines):
                            put(
                                key, "not_met", {"pointer_exists": True, "line_range_exists": False}
                            )
                            continue
                        content = "\n".join(lines[start - 1 : end])
                    if key == "PRJ-TEST-2":
                        count = sum(len(pattern.findall(content)) for pattern in TEST_CASE_PATTERNS)
                        outcome = "verified" if count >= 3 else "not_met"
                        detail = {
                            "pointer_exists": True,
                            "test_case_shapes": min(count, 3),
                            "minimum": 3,
                        }
                    elif key == "PRJ-DB-2":
                        count = sum(len(pattern.findall(content)) for pattern in TABLE_PATTERNS)
                        foreign_key = bool(FOREIGN_KEY_PATTERN.search(content))
                        outcome = "verified" if count >= 2 and foreign_key else "not_met"
                        detail = {
                            "pointer_exists": True,
                            "table_shapes": min(count, 2),
                            "foreign_key_shape": foreign_key,
                        }
                    elif key == "PRJ-TXN-2":
                        matched = bool(TRANSACTION_PATTERN.search(content))
                        outcome = "verified" if matched else "not_met"
                        detail = {"pointer_exists": True, "transaction_shape": matched}
                    else:
                        count = len(API_ROUTE_PATTERN.findall(content))
                        outcome = "verified" if count >= 3 else "not_met"
                        detail = {
                            "pointer_exists": True,
                            "route_shapes": min(count, 3),
                            "minimum": 3,
                        }
                    detail["pointer_path"] = path
                    if start is not None:
                        detail["start_line"] = start
                        detail["end_line"] = end
                    put(key, outcome, detail)

            return {
                "repository": full_name,
                "pinned_sha": sha,
                "owner_verified": True,
                "status": "succeeded",
                "safe_error_code": None,
                "results": [result_by_key[key] for key in rubric],
            }
        except ProjectCheckFailure as exc:
            return {
                "repository": full_name,
                "pinned_sha": sha,
                "owner_verified": True,
                "status": "partial",
                "safe_error_code": exc.code,
                "results": [
                    {
                        "criterion_key": row["key"],
                        "skill_key": row["skill_key"],
                        "level": row["level"],
                        "method": row["method"],
                        "outcome": "unavailable",
                        "detail": {"limitation": "A bounded public GitHub check was unavailable."},
                    }
                    for row in criteria
                ],
            }


def parse_github_reference(value: str | None) -> tuple[str, str]:
    if not value or len(value) > 2048:
        raise ValueError("A public GitHub repository reference is required.")
    from urllib.parse import urlsplit

    try:
        parsed = urlsplit(value)
    except ValueError:
        raise ValueError(
            "Repository reference must be https://github.com/<owner>/<repo>."
        ) from None
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.port not in (None, 443)
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Repository reference must be https://github.com/<owner>/<repo>.")
    path = parsed.path.strip("/")
    if path.endswith(".git"):
        path = path[:-4]
    parts = path.split("/")
    if len(parts) != 2 or any(not part for part in parts):
        raise ValueError("Repository reference must identify one public GitHub repository.")
    owner, repo = parts
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", owner) or not re.fullmatch(
        r"[A-Za-z0-9_.-]{1,100}", repo
    ):
        raise ValueError("Repository owner or name is invalid.")
    if repo.endswith(".git"):
        repo = repo[:-4]
    return owner, repo
