"""Authenticated identity and logout endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from nexgauge.core.db import get_session
from nexgauge.identity.auth import Principal, current_principal
from nexgauge.identity.models import User

router = APIRouter(tags=["identity"])


@router.post("/auth/logout", status_code=204)
def logout(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> Response:
    """Invalidate access tokens issued before logout; the desktop clears its refresh token."""
    user = db.get(User, principal.user_id)
    if user is not None:
        user.sessions_valid_after = datetime.now(UTC)
    return Response(status_code=204)
