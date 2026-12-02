"""Versioned skill catalog shared with product taxonomy files."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]


@lru_cache(maxsize=1)
def get_skills() -> list[dict[str, Any]]:
    here = Path(__file__).resolve()
    roots = (here.parents[3], here.parents[4])
    path = next(
        (
            root / "content/taxonomy/1.0/skills.yaml"
            for root in roots
            if (root / "content/taxonomy/1.0/skills.yaml").is_file()
        ),
        None,
    )
    if path is None:
        raise RuntimeError("The skill taxonomy is missing.")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    items = data.get("skills") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise RuntimeError("The skill taxonomy is invalid.")
    return items
