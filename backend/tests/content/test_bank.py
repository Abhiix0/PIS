from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from nexgauge.content.bank import load_bank, validate_all, validate_bank


def test_four_pending_draft_banks_are_complete_and_disabled():
    banks = validate_all()
    assert sum(len(bank["items"]) for bank in banks) == 72
    assert {bank["module_key"] for bank in banks} == {"PF", "BE", "DB", "SE"}
    assert all(
        item["status"] == "draft" and item["review"] == "pending"
        for bank in banks
        for item in bank["items"]
    )


@pytest.mark.parametrize(
    "mutation, message",
    [
        ("remove", "exactly three items"),
        ("unknown_skill", "skill or level"),
        ("wrong_module", "module/version"),
        ("duplicate_stem", "stems must be unique"),
        ("reviewed_required", "only reviewed active"),
    ],
)
def test_bank_validator_rejects_invalid_content(mutation, message):
    root = Path(__file__).resolve().parents[3] / "content/question_bank/1.0/pf.yaml"
    bank = deepcopy(yaml.safe_load(root.read_text(encoding="utf-8")))
    if mutation == "remove":
        bank["items"].pop()
    elif mutation == "unknown_skill":
        bank["items"][0]["skill_key"] = "PF.unknown"
    elif mutation == "wrong_module":
        bank["items"][0]["module_key"] = "BE"
    elif mutation == "duplicate_stem":
        bank["items"][1]["stem"] = bank["items"][0]["stem"]
    elif mutation == "reviewed_required":
        for item in bank["items"]:
            item["status"], item["review"] = "draft", "pending"
        with pytest.raises(ValueError, match=message):
            validate_bank(bank, require_reviewed=True)
        return
    with pytest.raises(ValueError, match=message):
        validate_bank(bank)


def test_single_choice_guess_limit_is_enforced():
    root = Path(__file__).resolve().parents[3] / "content/question_bank/1.0/pf.yaml"
    bank = load_bank(root)
    first = next(item for item in bank["items"] if item["level"] == 1)
    first["kind"] = "single"
    first["options"] = [{"id": key, "text": f"Choice {key}"} for key in "abcd"]
    first["answer_key"] = {"correct": "a"}
    group = [
        item
        for item in bank["items"]
        if item["skill_key"] == first["skill_key"] and item["level"] == first["level"]
    ]
    group[1]["kind"] = "single"
    group[1]["options"] = [{"id": key, "text": f"Choice {key}"} for key in "abcd"]
    group[1]["answer_key"] = {"correct": "a"}
    with pytest.raises(ValueError, match="at most one single-choice"):
        validate_bank(bank)
