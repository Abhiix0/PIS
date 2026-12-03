from __future__ import annotations

import pytest

from nexgauge.assessments.constants import get_assessment_thresholds
from nexgauge.assessments.scoring import result_for_skill, score_item, validate_response


@pytest.mark.parametrize(
    ("kind", "key", "answer", "expected"),
    [
        ("single", {"correct": "b"}, "b", True),
        ("single", {"correct": "b"}, "a", False),
        ("multi", {"correct": ["a", "c"]}, ["c", "a"], True),
        ("multi", {"correct": ["a", "c"]}, ["a"], False),
        ("exact", {"accept": ["HTTP 201"]}, " http   201 ", True),
        ("exact", {"accept": ["HTTP 201"]}, "HTTP 200", False),
    ],
)
def test_item_scoring(kind, key, answer, expected):
    assert score_item(kind, key, answer) is expected


def test_multi_response_rejects_duplicate_options():
    assert not validate_response("multi", [{"id": "a", "text": "A"}], ["a", "a"])


@pytest.mark.parametrize(
    ("l1_correct", "l1_answered", "l2_correct", "l2_answered", "expected"),
    [
        (2, 3, 2, 3, (2, "valid")),
        (1, 3, 3, 3, (0, "valid")),
        (2, 2, 3, 3, (None, "insufficient")),
        (2, 3, 3, 2, (1, "insufficient_level_2")),
        (2, 3, 1, 3, (1, "valid")),
    ],
)
def test_result_thresholds(l1_correct, l1_answered, l2_correct, l2_answered, expected):
    rules = get_assessment_thresholds()
    assert (
        result_for_skill(
            l1_correct,
            l1_answered,
            l2_correct,
            l2_answered,
            min_answered=rules.min_answered_per_level,
            l1_pass_correct=rules.l1_pass_correct,
            l2_pass_correct=rules.l2_pass_correct,
        )
        == expected
    )
