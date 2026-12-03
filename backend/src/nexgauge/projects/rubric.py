"""Validated, versioned project criterion definitions."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, cast

import yaml  # type: ignore[import-untyped]

EXPECTED = {
    "PRJ-VC-2": ("SE.version_control", 2, "D", False, "owner_commits"),
    "PRJ-VC-3": ("SE.version_control", 3, "D", False, "merged_pull_request"),
    "PRJ-CI-2": ("SE.delivery", 2, "D", False, "workflow_exists"),
    "PRJ-CI-3": ("SE.delivery", 3, "D", False, "successful_ci_and_dockerfile"),
    "PRJ-TEST-2": ("SE.testing", 2, "H", True, "test_file_shape"),
    "PRJ-TEST-3": ("SE.testing", 3, "D", False, "workflow_test_and_success"),
    "PRJ-DB-2": ("DB.modeling", 2, "H", True, "database_model_shape"),
    "PRJ-TXN-2": ("DB.transactions_integrity", 2, "H", True, "transaction_shape"),
    "PRJ-API-2": ("BE.api_design", 2, "H", True, "api_route_shape"),
}


@lru_cache(maxsize=1)
def load_rubric() -> dict[str, Any]:
    module = Path(__file__).resolve()
    root = next(
        base
        for base in (module.parents[3], module.parents[4])
        if (base / "content/rubrics/project-1.0.yaml").is_file()
    )
    try:
        document = yaml.safe_load(
            (root / "content/rubrics/project-1.0.yaml").read_text(encoding="utf-8")
        )
    except (OSError, yaml.YAMLError) as exc:
        raise RuntimeError(f"Project rubric could not be read ({type(exc).__name__}).") from None
    if not isinstance(document, dict) or document.get("version") != "1.0":
        raise RuntimeError("Project rubric version is invalid.")
    criteria = document.get("criteria")
    if not isinstance(criteria, list):
        raise RuntimeError("Project rubric criteria are invalid.")
    actual: dict[str, dict[str, Any]] = {}
    for raw in criteria:
        if not isinstance(raw, dict):
            raise RuntimeError("Project rubric contains an invalid criterion.")
        row = cast(dict[str, Any], raw)
        key = row.get("key")
        if key not in EXPECTED or key in actual:
            raise RuntimeError("Project rubric contains an unknown or duplicate criterion.")
        skill, level, method, needs_pointer, check_type = EXPECTED[key]
        check = row.get("check")
        if (
            row.get("skill_key") != skill
            or row.get("level") != level
            or row.get("method") != method
            or row.get("needs_pointer") is not needs_pointer
            or not isinstance(row.get("description"), str)
            or not row["description"].strip()
            or not isinstance(check, dict)
            or check.get("type") != check_type
        ):
            raise RuntimeError(f"Project rubric criterion {key} does not match its contract.")
        actual[key] = row
    if set(actual) != set(EXPECTED):
        raise RuntimeError("Project rubric is missing required criteria.")
    return {"version": "1.0", "criteria": [actual[key] for key in EXPECTED]}


def criterion_map() -> dict[str, dict[str, Any]]:
    return {row["key"]: row for row in load_rubric()["criteria"]}


def normalize_pointer(value: str | None) -> str | None:
    if value is None:
        return None
    if not value or len(value) > 512 or any(ord(char) < 32 for char in value):
        raise ValueError("File pointer must be a bounded repository-relative path.")
    normalized = value.replace("\\", "/")
    segments = normalized.split("/")
    if normalized.startswith("/") or any(part in {"", ".", ".."} for part in segments):
        raise ValueError("File pointer must not be absolute or traverse parent directories.")
    if ":" in segments[0]:
        raise ValueError("File pointer must be repository-relative.")
    return normalized
