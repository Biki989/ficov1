"""Login rate limiting.

Database-backed sliding-window counter per identifier+IP. Redis is used in the
docker-compose deployment for shared state; this local implementation keeps the
API dependency-free and testable (see ARCHITECTURE_DECISIONS.md, AD-06).
"""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AuditLog


def login_attempts_in_window(db: Session, identifier: str, ip: str | None) -> int:
    since = datetime.utcnow() - timedelta(minutes=settings.rate_limit_login_window_minutes)
    q = select(AuditLog).where(
        AuditLog.action == "auth.login_attempt",
        AuditLog.created_at >= since,
    )
    rows = db.scalars(q).all()
    hits = 0
    for row in rows:
        ident = (row.detail_json or {}).get("identifier", "")
        row_ip = row.ip or ""
        if identifier and ident == identifier:
            hits += 1
        elif ip and row_ip == ip and ident == "":
            hits += 1
    return hits


def check_login_rate(db: Session, identifier: str, ip: str | None) -> None:
    from .errors import AppError
    if login_attempts_in_window(db, identifier, ip) >= settings.rate_limit_login_attempts:
        raise AppError(
            code="RATE_LIMITED",
            message="Too many login attempts. Try again later.",
            status_code=429,
        )
