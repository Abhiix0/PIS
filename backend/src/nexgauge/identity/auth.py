"""OIDC bearer-token verification and authenticated user provisioning."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient, PyJWKClientConnectionError, PyJWKClientError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from nexgauge.core.db import get_session
from nexgauge.core.settings import Settings, get_settings
from nexgauge.identity.models import User

_LOGGER = logging.getLogger("nexgauge.identity")
_BEARER = HTTPBearer(auto_error=False)
_NO_SESSION_REVOCATION = datetime.fromtimestamp(0, UTC)
_GOOGLE_ISSUER = "https://accounts.google.com"


@dataclass(frozen=True)
class Principal:
    """Identity derived only from a cryptographically verified token."""

    user_id: uuid.UUID
    issuer: str
    subject: str


@lru_cache(maxsize=8)
def _jwks_client(url: str) -> PyJWKClient:
    return PyJWKClient(url, cache_keys=True, timeout=5)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="A valid bearer token is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def current_principal(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_BEARER)],
    db: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    """Verify RS256 signature and required OIDC claims, then provision by (iss, sub)."""
    if credentials is None:
        raise _unauthorized()
    if not settings.auth_issuer or not settings.auth_audience or not settings.auth_jwks_url:
        _LOGGER.error(
            "authentication is not configured",
            extra={"request_id": getattr(request.state, "request_id", None)},
        )
        raise HTTPException(status_code=503, detail="Authentication is not configured.")

    accepted_issuers = [settings.auth_issuer]
    # Google documents both strings as valid ID-token issuer values. Store the
    # documented canonical issuer so the same Google account maps to one row.
    if settings.auth_issuer == _GOOGLE_ISSUER:
        accepted_issuers.append("accounts.google.com")

    try:
        key = (
            _jwks_client(settings.auth_jwks_url)
            .get_signing_key_from_jwt(credentials.credentials)
            .key
        )
        claims = jwt.decode(
            credentials.credentials,
            key,
            algorithms=["RS256"],
            issuer=accepted_issuers,
            audience=settings.auth_audience,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except PyJWKClientConnectionError as exc:
        _LOGGER.warning(
            "identity provider keys are unavailable",
            extra={"request_id": getattr(request.state, "request_id", None)},
        )
        raise HTTPException(
            status_code=503, detail="Identity verification is unavailable."
        ) from exc
    except PyJWKClientError:
        _LOGGER.info(
            "identity signing key rejected",
            extra={"request_id": getattr(request.state, "request_id", None)},
        )
        raise _unauthorized() from None
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        _LOGGER.info(
            "bearer token rejected",
            extra={"request_id": getattr(request.state, "request_id", None)},
        )
        raise _unauthorized() from None

    token_issuer = claims.get("iss")
    subject = claims.get("sub")
    issued_at = claims.get("iat")
    if (
        token_issuer not in accepted_issuers
        or not isinstance(subject, str)
        or not subject
        or len(subject) > 255
        or not isinstance(issued_at, (int, float))
        or isinstance(issued_at, bool)
    ):
        raise _unauthorized()

    issuer = settings.auth_issuer

    email_claim = claims.get("email")
    email = email_claim if isinstance(email_claim, str) and len(email_claim) <= 320 else None
    statement = (
        insert(User)
        .values(
            auth_issuer=issuer,
            auth_subject=subject,
            email=email,
            sessions_valid_after=_NO_SESSION_REVOCATION,
        )
        .on_conflict_do_nothing(constraint="uq_users_identity_issuer_subject")
    )
    db.execute(statement)
    user = db.scalar(
        select(User)
        .where(User.auth_issuer == issuer, User.auth_subject == subject)
        .with_for_update()
    )
    if user is None:
        raise HTTPException(status_code=503, detail="Account provisioning is unavailable.")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Account is not active.")
    if datetime.fromtimestamp(float(issued_at), UTC) < user.sessions_valid_after:
        raise _unauthorized()

    request.state.user_id = user.id
    return Principal(user_id=user.id, issuer=issuer, subject=subject)
