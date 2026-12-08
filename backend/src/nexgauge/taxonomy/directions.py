"""Load the versioned career direction catalog shipped with NexGauge."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, TypedDict

import yaml  # type: ignore[import-untyped]


class Direction(TypedDict):
    key: str
    label: str
    description: str


@lru_cache(maxsize=1)
def get_direction_catalog() -> tuple[dict[str, Any], ...]:
    """Read public labels from the same taxonomy document used by the product plan."""
    here = Path(__file__).resolve()
    content_dir = next(
        (
            base / "content"
            for base in (here.parents[3], here.parents[4])
            if (base / "content").is_dir()
        ),
        None,
    )
    if content_dir is None:
        raise RuntimeError("The career direction catalog is missing from the application image.")
    path = content_dir / "taxonomy" / "1.0" / "directions.yaml"
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    directions = document.get("directions") if isinstance(document, dict) else None
    if not isinstance(directions, list):
        raise RuntimeError("The career direction catalog is invalid.")
    result: list[dict[str, Any]] = []
    for row in directions:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(key), str) and row[key] for key in ("key", "label", "description")
        ):
            raise RuntimeError("The career direction catalog contains an invalid entry.")
        result.append(row)
    if not result or len({item["key"] for item in result}) != len(result):
        raise RuntimeError("The career direction catalog must contain unique keys.")
    return tuple(result)


def get_directions() -> tuple[Direction, ...]:
    return tuple(
        Direction(key=row["key"], label=row["label"], description=row["description"])
        for row in get_direction_catalog()
    )
