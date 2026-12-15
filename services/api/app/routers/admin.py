"""Administration: user management, organisation, jobs, health, audit explorer."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..core.audit import audit
from ..core.deps import get_current_user, require_roles
from ..core.errors import AppError
from ..core.security import hash_password
from ..db import get_db
from ..models import (AuditLog, BackgroundJob, ImportRecord, Notification,
                      Session as DbSession, User, UserRole)

router = APIRouter(prefix="/admin", tags=["admin"])

ADMIN_ROLES = ("super_admin", "state_admin")


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(max_length=200)
    role: str
    district_id: str | None = None
    phone: str | None = Field(default=None, max_length=20)
    temporary_password: str | None = Field(default=None, min_length=8, max_length=200)


@router.get("/users")
def list_users(role: str | None = None, q: str | None = None,
               user: User = Depends(require_roles(*ADMIN_ROLES, "district_officer")),
               db: Session = Depends(get_db)):
    qy = select(User)
    if role:
        qy = qy.where(User.role == role)
    if q:
        qy = qy.where(User.email.ilike(f"%{q}%") | User.full_name.ilike(f"%{q}%"))
    if user.role == "district_officer":
        qy = qy.where(User.district_id == user.district_id)
    users = db.scalars(qy.order_by(User.created_at.desc())).all()
    return [{"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
             "district_id": u.district_id, "is_active": u.is_active,
             "mfa_enabled": u.mfa_enabled,
             "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None}
            for u in users]


@router.post("/users", status_code=201)
def create_user(payload: UserCreate, user: User = Depends(require_roles(*ADMIN_ROLES)),
                db: Session = Depends(get_db)):
    if payload.role not in [r.value for r in UserRole]:
        raise AppError("INVALID_ROLE", f"Unknown role {payload.role}", 422)
    if db.scalar(select(func.count(User.id)).where(User.email == payload.email.lower())):
        raise AppError("EMAIL_EXISTS", "A user with this email exists", 409)
    temp = payload.temporary_password or "Fico-" + __import__("secrets").token_urlsafe(9)
    new_user = User(email=payload.email.lower(), full_name=payload.full_name,
                    password_hash=hash_password(temp), role=payload.role,
                    district_id=payload.district_id, phone=payload.phone,
                    invited_by=user.id, must_change_password=True)
    db.add(new_user)
    db.flush()
    db.add(Notification(user_id=new_user.id, kind="account",
                        title="Welcome to FICO",
                        body="Your account was created. Please change the temporary "
                             "password on first sign-in."))
    audit(db, actor=user, action="admin.user_created", entity_type="user",
          entity_id=new_user.id, detail={"role": payload.role})
    db.commit()
    return {"id": new_user.id, "temporary_password": temp}


class UserPatch(BaseModel):
    role: str | None = None
    district_id: str | None = None
    is_active: bool | None = None
    full_name: str | None = None


@router.patch("/users/{user_id}")
def patch_user(user_id: str, payload: UserPatch,
               user: User = Depends(require_roles(*ADMIN_ROLES)),
               db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    changes = {}
    if payload.role is not None:
        target.role = payload.role
        changes["role"] = payload.role
    if payload.district_id is not None:
        target.district_id = payload.district_id
        changes["district_id"] = payload.district_id
    if payload.is_active is not None:
        target.is_active = payload.is_active
        changes["is_active"] = payload.is_active
        if not payload.is_active:
            db.query(DbSession).filter(DbSession.user_id == target.id).update(
                {"revoked_at": func.now()}, synchronize_session=False)
    if payload.full_name is not None:
        target.full_name = payload.full_name
        changes["full_name"] = payload.full_name
    audit(db, actor=user, action="admin.user_updated", entity_type="user",
          entity_id=user_id, detail=changes)
    db.commit()
    return {"ok": True, "changes": changes}


@router.get("/audit-logs")
def audit_logs(action: str | None = None, entity_type: str | None = None,
               page: int = 1, page_size: int = 50,
               user: User = Depends(require_roles(*ADMIN_ROLES)),
               db: Session = Depends(get_db)):
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action == action)
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    rows = db.scalars(q.order_by(AuditLog.created_at.desc())
                      .offset((page - 1) * page_size).limit(min(page_size, 200))).all()
    return [{"id": a.id, "actor_id": a.actor_id, "actor_role": a.actor_role,
             "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id,
             "detail": a.detail_json, "ip": a.ip, "created_at": a.created_at.isoformat()}
            for a in rows]


@router.get("/system")
def system_health(user: User = Depends(require_roles(*ADMIN_ROLES)),
                  db: Session = Depends(get_db)):
    jobs = db.execute(select(BackgroundJob.status, func.count(BackgroundJob.id))
                      .group_by(BackgroundJob.status)).all()
    imports = db.scalars(select(ImportRecord).order_by(
        ImportRecord.created_at.desc()).limit(20)).all()
    return {
        "environment": settings.environment,
        "demo_mode": settings.demo_mode,
        "api_version": settings.version,
        "jobs": {status: int(count) for status, count in jobs},
        "imports": [{"id": i.id, "kind": i.kind, "filename": i.filename,
                     "total": i.total_rows, "imported": i.imported_rows,
                     "skipped": i.skipped_rows, "created_at": i.created_at.isoformat()}
                    for i in imports],
        "users_total": int(db.scalar(select(func.count(User.id))) or 0),
    }


@router.get("/jobs")
def list_jobs(user: User = Depends(require_roles(*ADMIN_ROLES)),
              db: Session = Depends(get_db)):
    rows = db.scalars(select(BackgroundJob).order_by(
        BackgroundJob.created_at.desc()).limit(50)).all()
    return [{"id": j.id, "kind": j.kind, "status": j.status, "attempts": j.attempts,
             "payload": j.payload_json, "error": j.error,
             "created_at": j.created_at.isoformat(),
             "finished_at": j.finished_at.isoformat() if j.finished_at else None}
            for j in rows]


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: str, user: User = Depends(require_roles(*ADMIN_ROLES)),
              db: Session = Depends(get_db)):
    job = db.get(BackgroundJob, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    job.status = "queued"
    job.attempts = 0
    job.error = None
    audit(db, actor=user, action="admin.job_retried", entity_type="background_job",
          entity_id=job_id)
    db.commit()
    return {"ok": True}
