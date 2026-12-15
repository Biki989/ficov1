"""Request dependencies: current user resolution and role-based guards.

Access control is enforced server-side on every route (never only in the
frontend). District-scoped roles may only touch resources inside their
district unless the action is explicitly state-level.
"""
from fastapi import Depends, HTTPException, Request
from jwt import PyJWTError
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Session as DbSession
from ..models import User, UserRole
from .errors import not_found
from .security import decode_access_token

STATE_LEVEL_ROLES = {
    UserRole.super_admin.value,
    UserRole.state_admin.value,
    UserRole.statistician.value,
    UserRole.researcher.value,
}


def bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"code": "NO_AUTH",
                                                     "message": "Authentication required"})
    return header.removeprefix("Bearer ").strip()


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = bearer_token(request)
    try:
        payload = decode_access_token(token)
    except PyJWTError:
        raise HTTPException(status_code=401, detail={"code": "TOKEN_INVALID",
                                                     "message": "Invalid or expired token"})
    user = db.get(User, payload.get("sub"))
    if not user or not user.is_active:
        raise not_found()
    # Session-inactivity guard: user must hold an unexpired, unrevoked session.
    active = db.query(DbSession).filter(
        DbSession.user_id == user.id,
        DbSession.revoked_at.is_(None),
        DbSession.expires_at > datetime_now(),
    ).first()
    if active is None:
        raise HTTPException(status_code=401, detail={"code": "SESSION_EXPIRED",
                                                     "message": "Session expired; sign in again"})
    request.state.user = user
    return user


def datetime_now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


def require_roles(*roles: str):
    """Route guard for allowed roles."""

    def guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail={"code": "FORBIDDEN",
                                                         "message": "Insufficient role"})
        return user

    return guard


GOVERNMENT_ROLES = (
    UserRole.super_admin.value, UserRole.state_admin.value,
    UserRole.district_officer.value, UserRole.field_surveyor.value,
    UserRole.verification_officer.value, UserRole.statistician.value,
    UserRole.researcher.value,
)


def require_government(user: User = Depends(get_current_user)) -> User:
    if user.role not in GOVERNMENT_ROLES:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN",
                                                     "message": "Government account required"})
    return user


def require_district_access(user: User, district_id: str | None) -> bool:
    """True when the user may access the given district (None = state-wide)."""
    if user.role in STATE_LEVEL_ROLES:
        return True
    if user.role in (UserRole.district_officer.value, UserRole.field_surveyor.value,
                     UserRole.verification_officer.value):
        return district_id is not None and user.district_id == district_id
    return False


def check_district_access(user: User, district_id: str | None) -> None:
    if not require_district_access(user, district_id):
        raise HTTPException(status_code=403, detail={"code": "DISTRICT_FORBIDDEN",
                                                     "message": "Outside your district scope"})


def mfa_required_for(user: User) -> bool:
    privileged = {r.strip() for r in settings.mfa_required_roles.split(",")}
    return user.role in privileged and settings.environment == "production"
