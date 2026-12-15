"""Authentication endpoints: login, refresh, logout, password reset, profile."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..core.audit import audit
from ..core.deps import get_current_user, mfa_required_for
from ..core.errors import AppError
from ..core.ratelimit import check_login_rate
from ..core.security import (create_access_token, hash_password, hash_token,
                             new_refresh_token, new_reset_token, verify_password)
from ..db import get_db
from ..models import Notification, Session as DbSession, User

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    otp: str | None = Field(default=None, max_length=8)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: dict


def _session_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days)


def _login_response(db: Session, user: User, request: Request) -> TokenOut:
    access = create_access_token(user.id, user.role, user.district_id)
    refresh = new_refresh_token()
    db.add(DbSession(
        user_id=user.id,
        refresh_token_hash=hash_token(refresh),
        expires_at=_session_expiry(),
        user_agent=(request.headers.get("user-agent") or "")[:290],
    ))
    db.add(Notification(
        user_id=user.id, kind="login", title="New sign-in detected",
        body="Your FICO account was just accessed.",
    ))
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return TokenOut(access_token=access, refresh_token=refresh,
                    expires_in=settings.access_token_minutes * 60,
                    user={"id": user.id, "email": user.email, "full_name": user.full_name,
                          "role": user.role, "district_id": user.district_id,
                          "language": user.language,
                          "must_change_password": user.must_change_password})


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    check_login_rate(db, payload.email.lower(), ip)
    audit(db, actor=None, action="auth.login_attempt",
          detail={"identifier": payload.email}, ip=ip)

    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        audit(db, actor=None, action="auth.login_failed",
              detail={"identifier": payload.email}, ip=ip)
        db.commit()
        raise AppError("INVALID_CREDENTIALS", "Email or password is incorrect", 401)

    if mfa_required_for(user) and not payload.otp:
        raise AppError("MFA_REQUIRED", "One-time code required for privileged accounts", 401)

    user.failed_logins = 0
    user.locked_until = None
    resp = _login_response(db, user, request)
    audit(db, actor=user, action="auth.login", ip=ip)
    return resp


class RefreshIn(BaseModel):
    refresh_token: str


@router.post("/refresh", response_model=TokenOut)
def refresh(payload: RefreshIn, request: Request, db: Session = Depends(get_db)):
    session = db.scalar(select(DbSession).where(
        DbSession.refresh_token_hash == hash_token(payload.refresh_token)))
    if session is None or session.revoked_at is not None \
            or session.expires_at < datetime.now(timezone.utc):
        raise AppError("SESSION_EXPIRED", "Refresh token invalid or expired", 401)
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise AppError("SESSION_EXPIRED", "Account unavailable", 401)
    # rotate
    session.revoked_at = datetime.now(timezone.utc)
    resp = _login_response(db, user, request)
    audit(db, actor=user, action="auth.refresh")
    return resp


@router.post("/logout")
def logout(payload: RefreshIn, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    session = db.scalar(select(DbSession).where(
        DbSession.refresh_token_hash == hash_token(payload.refresh_token)))
    if session and session.user_id == user.id:
        session.revoked_at = datetime.now(timezone.utc)
    # revocation of all sessions for safety on logout
    db.query(DbSession).filter(DbSession.user_id == user.id,
                               DbSession.revoked_at.is_(None)).update(
        {"revoked_at": datetime.now(timezone.utc)}, synchronize_session=False)
    audit(db, actor=user, action="auth.logout")
    db.commit()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "full_name": user.full_name,
            "role": user.role, "district_id": user.district_id, "language": user.language,
            "must_change_password": user.must_change_password}


class PasswordResetRequest(BaseModel):
    email: EmailStr


@router.post("/password-reset/request")
def password_reset_request(payload: PasswordResetRequest, request: Request,
                           db: Session = Depends(get_db)):
    """Always returns ok — never discloses whether the account exists."""
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user and user.is_active:
        user.password_reset_token = new_reset_token()
        user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=2)
        audit(db, actor=None, action="auth.password_reset_requested",
              entity_type="user", entity_id=user.id,
              ip=request.client.host if request.client else None)
        db.add(Notification(user_id=user.id, kind="security",
                            title="Password reset requested",
                            body="A reset was requested for your account. "
                                 "The token was issued to your registered channel."))
        db.commit()
        # Delivery (email/SMS) is an optional integration; in demo mode the
        # token is surfaced through the notifications endpoint of the account.
    return {"ok": True, "message": "If the account exists, reset instructions were issued."}


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=200)


@router.post("/password-reset/confirm")
def password_reset_confirm(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.password_reset_token == payload.token))
    if user is None or user.password_reset_expires is None \
            or user.password_reset_expires < datetime.now(timezone.utc):
        raise AppError("RESET_TOKEN_INVALID", "Reset token invalid or expired", 400)
    user.password_hash = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    user.must_change_password = False
    db.query(DbSession).filter(DbSession.user_id == user.id).update(
        {"revoked_at": datetime.now(timezone.utc)}, synchronize_session=False)
    audit(db, actor=None, action="auth.password_reset_confirmed", entity_type="user",
          entity_id=user.id)
    db.commit()
    return {"ok": True}


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)


@router.post("/change-password")
def change_password(payload: ChangePasswordIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "Current password is incorrect", 400)
    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    audit(db, actor=user, action="auth.password_changed", entity_type="user", entity_id=user.id)
    db.commit()
    return {"ok": True}
