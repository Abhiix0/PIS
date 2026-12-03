"""Server-side scoring rules for assessment answers."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def normalize_exact(value: str) -> str:
    return " ".join(value.strip().casefold().split())


def score_item(kind: str, answer_key: dict[str, Any], response: Any) -> bool:
    if kind == "single":
        return isinstance(response, str) and response == answer_key.get("correct")
    if kind == "multi":
        correct = answer_key.get("correct")
        return (
            isinstance(response, list)
            and all(isinstance(value, str) for value in response)
            and len(response) == len(set(response))
            and isinstance(correct, list)
            and set(response) == set(correct)
        )
    if kind == "exact":
        accepts = answer_key.get("accept")
        return (
            isinstance(response, str)
            and isinstance(accepts, list)
            and any(
                isinstance(value, str) and normalize_exact(response) == normalize_exact(value)
                for value in accepts
            )
        )
    return False


def result_for_skill(
    l1_correct: int,
    l1_answered: int,
    l2_correct: int,
    l2_answered: int,
    *,
    min_answered: int,
    l1_pass_correct: int,
    l2_pass_correct: int,
) -> tuple[int | None, str]:
    """Return level/status. Unanswered items cannot establish either level."""
    if l1_answered < min_answered:
        return None, "insufficient"
    level_one = l1_correct >= l1_pass_correct
    if not level_one:
        return 0, "valid"
    if l2_answered < min_answered:
        return 1, "insufficient_level_2"
    return (2 if l2_correct >= l2_pass_correct else 1), "valid"


def validate_response(kind: str, options: Sequence[dict[str, str]] | None, value: Any) -> bool:
    """Check shape and option references without revealing correctness."""
    option_ids = {option["id"] for option in options or []}
    if kind == "single":
        return isinstance(value, str) and value in option_ids
    if kind == "multi":
        return (
            isinstance(value, list)
            and bool(value)
            and all(isinstance(item, str) and item in option_ids for item in value)
            and len(value) == len(set(value))
        )
    if kind == "exact":
        return isinstance(value, str) and len(value) <= 500
    return False
