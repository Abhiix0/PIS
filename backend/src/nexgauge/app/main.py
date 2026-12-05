"""FastAPI application factory and composition root."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from nexgauge.app.assessments import router as assessments_router
from nexgauge.app.evidence import router as evidence_router
from nexgauge.app.health import router as health_router
from nexgauge.app.privacy import router as privacy_router
from nexgauge.app.profiles import router as profiles_router
from nexgauge.app.projects import router as projects_router
from nexgauge.app.recommendations import router as recommendations_router
from nexgauge.app.snapshots import router as snapshots_router
from nexgauge.core.errors import install_error_handlers
from nexgauge.core.logging import setup_logging
from nexgauge.core.middleware import (
    BodySizeLimitMiddleware,
    RequestIDMiddleware,
    RequestLoggingMiddleware,
)
from nexgauge.core.settings import Settings, get_settings
from nexgauge.identity.router import router as identity_router

DESCRIPTION = (
    "NexGauge is an evidence-based Personal Career Intelligence System. "
    "It shows which software skills a student has demonstrated vs only claimed "
    "vs unknown, with traceable next steps and immutable history. No composite "
    "score; no placement or hiring prediction."
)


def create_app(settings: Settings | None = None) -> FastAPI:
    setup_logging()
    app_settings = settings or get_settings()

    app = FastAPI(
        title="NexGauge",
        version="0.1.0",
        description=DESCRIPTION,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "PUT", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # Middleware order (outermost -> innermost): CORS, Logging, RequestID, BodySize.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=app_settings.max_request_body_bytes)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(RequestLoggingMiddleware)

    install_error_handlers(app)

    app.include_router(health_router)
    app.include_router(identity_router)
    # Privacy routes are application compositions across owner-scoped domain models.
    app.include_router(profiles_router)
    app.include_router(evidence_router)
    app.include_router(assessments_router)
    app.include_router(projects_router)
    app.include_router(privacy_router)
    app.include_router(recommendations_router)
    app.include_router(snapshots_router)

    return app


app = create_app()
