"""Audit trail helper — every consequential mutation is recorded."""
from sqlalchemy.orm import Session

from ..models import AuditLog, User


def audit(db: Session, *, actor: User | None, action: str, entity_type: str | None = None,
          entity_id: str | None = None, detail: dict | None = None, ip: str | None = None) -> None:
    """Insert an audit row. Never stores secrets or personal message bodies."""
    db.add(AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        detail_json=detail or {},
        ip=ip,
    ))
