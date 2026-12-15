"""In-app notification centre."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.deps import get_current_user
from ..db import get_db
from ..models import Notification, User

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(unread_only: bool = False,
                       user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    rows = db.scalars(q.order_by(Notification.created_at.desc()).limit(100)).all()
    return [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body,
             "link": n.link, "read_at": n.read_at.isoformat() if n.read_at else None,
             "created_at": n.created_at.isoformat()} for n in rows]


@router.post("/read")
def mark_read(notification_id: str | None = None,
              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    if notification_id:
        n = db.get(Notification, notification_id)
        if n and n.user_id == user.id:
            n.read_at = now
    else:
        for n in db.scalars(select(Notification).where(
                Notification.user_id == user.id, Notification.read_at.is_(None))):
            n.read_at = now
    db.commit()
    return {"ok": True}
