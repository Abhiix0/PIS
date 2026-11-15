"""Health endpoints.

`GET /health` is a liveness check (no dependencies). `GET /health/ready` is
added in Prompt 1.2 once the database exists.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
