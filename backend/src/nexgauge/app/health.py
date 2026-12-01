"""Health endpoints.

`GET /health` is a liveness check (no dependencies).
`GET /health/ready` checks DB connectivity and Alembic migration head.
"""

from __future__ import annotations

import logging

from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import APIRouter, HTTPException
from sqlalchemy import text

_LOGGER = logging.getLogger("nexgauge.health")
router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def health_ready() -> dict[str, str]:
    """Readiness probe: check DB connectivity and Alembic migration head."""
    try:
        from nexgauge.core.db import get_engine

        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))

            # Check that the DB is at the latest migration head.
            alembic_cfg = AlembicConfig()
            # scripts live relative to backend/ package root
            import pathlib

            scripts_dir = pathlib.Path(__file__).resolve().parents[3] / "alembic"
            alembic_cfg.set_main_option("script_location", str(scripts_dir))
            script = ScriptDirectory.from_config(alembic_cfg)
            heads = set(script.get_heads())

            migration_ctx = MigrationContext.configure(conn)
            current = set(migration_ctx.get_current_heads())

            if not current.issuperset(heads) or not heads:
                raise HTTPException(
                    status_code=503,
                    detail=f"Migrations not at head. Current: {current}, heads: {heads}",
                )
    except HTTPException:
        raise
    except Exception as exc:
        _LOGGER.warning("readiness check failed", extra={"reason_code": str(exc)[:80]})
        raise HTTPException(status_code=503, detail="Database unavailable") from exc

    return {"status": "ready"}
