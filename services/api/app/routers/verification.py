"""Verification centre: inbox of records needing human review.

Anomaly scores support review prioritisation only — they can never
automatically reject a farmer's records (mandate §8.8). Every resolution is
audited with a documented reason and a complete revision trail.
"""
import random
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import get_current_user, require_roles
from ..core.errors import AppError, Page, not_found, paginated
from ..db import get_db
from ..models import (HarvestEvent, Resource, SampleSelection, SurveyAssignment,
                      SurveyResponse, User, VerificationTask, VerificationTaskKind,
                      VerificationStatus, VisitStatus)

router = APIRouter(prefix="/verification", tags=["verification"])

REVIEWER_ROLES = ("super_admin", "state_admin", "verification_officer", "district_officer")


@router.get("/tasks")
def list_tasks(status: str | None = None, kind: str | None = None,
               page: int = 1, page_size: int = 25,
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(VerificationTask)
    count_q = select(func.count(VerificationTask.id))
    if status:
        q = q.where(VerificationTask.status == status)
        count_q = count_q.where(VerificationTask.status == status)
    if kind:
        q = q.where(VerificationTask.kind == kind)
        count_q = count_q.where(VerificationTask.kind == kind)
    total = db.scalar(count_q) or 0
    pg = Page(page, page_size)
    rows = db.scalars(q.order_by(VerificationTask.created_at.desc())
                      .offset(pg.offset).limit(pg.page_size)).all()
    entity_context = {}
    if rows:
        event_ids = [t.entity_id for t in rows if t.entity_type == "harvest_event"]
        events = {e.id: e for e in db.scalars(select(HarvestEvent).where(
            HarvestEvent.id.in_(event_ids)))} if event_ids else {}
        resource_ids = {e.resource_id for e in events.values()}
        res = {r.id: r for r in db.scalars(select(Resource).where(
            Resource.id.in_(resource_ids)))} if resource_ids else {}
        entity_context = {eid: {"kg": ev.total_weight_kg, "date": ev.harvest_date,
                                "method": ev.measurement_method,
                                "resource_code": res[ev.resource_id].resource_code
                                if ev.resource_id in res else None}
                          for eid, ev in events.items()}
    return paginated([{
        "id": t.id, "kind": t.kind, "entity_type": t.entity_type, "entity_id": t.entity_id,
        "entity_context": entity_context.get(t.entity_id),
        "anomaly_score": t.anomaly_score, "reason": t.reason, "status": t.status,
        "assigned_to": t.assigned_to, "reviewer_id": t.reviewer_id,
        "resolution_note": t.resolution_note, "reopened_count": t.reopened_count,
        "created_at": t.created_at.isoformat(),
        "resolved_at": t.resolved_at.isoformat() if t.resolved_at else None,
    } for t in rows], int(total), pg)


@router.post("/tasks/generate")
def generate_tasks(user: User = Depends(require_roles(*REVIEWER_ROLES)),
                   db: Session = Depends(get_db)):
    """Run detection heuristics and create review tasks (idempotent per entity)."""
    created = 0

    def exists(kind, entity_id) -> bool:
        return db.scalar(select(func.count(VerificationTask.id)).where(
            VerificationTask.kind == kind, VerificationTask.entity_id == entity_id,
            VerificationTask.status == "open")) > 0

    # GPS inconsistencies: recorded visit GPS > 2 km from registered location.
    for a in db.scalars(select(SurveyAssignment).where(
            SurveyAssignment.gps_lat.isnot(None))).all():
        r = db.get(Resource, a.resource_id)
        if not r:
            continue
        dist_deg = ((a.gps_lat - r.latitude) ** 2 + (a.gps_lon - r.longitude) ** 2) ** 0.5
        if dist_deg > 0.02 and not exists("gps_inconsistency", a.id):
            db.add(VerificationTask(
                kind=VerificationTaskKind.gps_inconsistency.value,
                entity_type="survey_assignment", entity_id=a.id,
                anomaly_score=min(1.0, dist_deg / 0.1),
                reason=f"Visit GPS is {dist_deg * 111:.1f} km from the registered "
                       f"location of {r.resource_code}."))
            created += 1

    # Incomplete surveys: visits submitted long ago without an approved response.
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    for a in db.scalars(select(SurveyAssignment).where(
            SurveyAssignment.status == VisitStatus.submitted.value)).all():
        if a.created_at < cutoff and not exists("incomplete_survey", a.id):
            db.add(VerificationTask(
                kind=VerificationTaskKind.incomplete_survey.value,
                entity_type="survey_assignment", entity_id=a.id,
                reason="Visit submitted over 7 days ago and still not reviewed."))
            created += 1

    # Random verification: ~5% of approved events (randomly selected).
    approved_events = db.scalars(select(HarvestEvent).where(
        HarvestEvent.status == "approved")).all()
    for e in approved_events:
        if random.random() < 0.05 and not exists("random_verification", e.id):
            db.add(VerificationTask(
                kind=VerificationTaskKind.random_verification.value,
                entity_type="harvest_event", entity_id=e.id,
                reason="Randomly selected for verification (quality assurance sample)."))
            created += 1

    audit(db, actor=user, action="verification.generate", detail={"created": created})
    db.commit()
    return {"created": created}


class ResolutionIn(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|clarified|reopened)$")
    note: str = Field(min_length=3, max_length=500)
    measured_value_json: dict | None = None


@router.post("/tasks/{task_id}/resolve")
def resolve_task(task_id: str, payload: ResolutionIn,
                 user: User = Depends(require_roles(*REVIEWER_ROLES)),
                 db: Session = Depends(get_db)):
    task = db.get(VerificationTask, task_id)
    if task is None:
        raise not_found()
    if task.status in ("approved",):
        if payload.decision == "reopened":
            task.reopened_count += 1
        else:
            raise AppError("ALREADY_RESOLVED", "Task already approved; reopen instead", 409)
    task.status = payload.decision
    task.reviewer_id = user.id
    task.resolution_note = payload.note
    task.measured_value_json = payload.measured_value_json
    task.resolved_at = datetime.now(timezone.utc)

    if payload.decision == "rejected" and task.entity_type == "harvest_event":
        event = db.get(HarvestEvent, task.entity_id)
        if event:
            event.status = "rejected"
    if payload.decision == "approved" and task.entity_type == "harvest_event":
        event = db.get(HarvestEvent, task.entity_id)
        if event and event.status == "submitted":
            event.status = "approved"
            if payload.measured_value_json and "total_weight_kg" in payload.measured_value_json:
                measured = float(payload.measured_value_json["total_weight_kg"])
                event.total_weight_kg = measured
                event.measurement_method = "sample_weighing"

    audit(db, actor=user, action="verification.resolved", entity_type="verification_task",
          entity_id=task_id, detail={"decision": payload.decision})
    db.commit()
    return {"ok": True, "status": task.status}


class WeighingIn(BaseModel):
    task_id: str
    sample_size: int = Field(gt=0)
    total_sample_weight_kg: float = Field(gt=0)
    instrument: str = Field(max_length=120)
    instrument_uncertainty_kg: float | None = Field(default=None, ge=0)
    procedure_note: str | None = Field(default=None, max_length=400)


@router.post("/sample-weighing")
def record_sample_weighing(payload: WeighingIn,
                           user: User = Depends(require_roles(*REVIEWER_ROLES, "field_surveyor")),
                           db: Session = Depends(get_db)):
    """Sample weighing evidence: measured sample, instrument and uncertainty."""
    task = db.get(VerificationTask, payload.task_id)
    if task is None:
        raise not_found()
    mean_fish = payload.total_sample_weight_kg / payload.sample_size
    task.measured_value_json = {
        "sample_size": payload.sample_size,
        "total_sample_weight_kg": payload.total_sample_weight_kg,
        "mean_fish_weight_kg": round(mean_fish, 4),
        "instrument": payload.instrument,
        "instrument_uncertainty_kg": payload.instrument_uncertainty_kg,
        "procedure_note": payload.procedure_note,
        "recorded_by": user.id,
    }
    task.kind = VerificationTaskKind.sample_weighing.value
    audit(db, actor=user, action="verification.sample_weighing", entity_type="verification_task",
          entity_id=payload.task_id)
    db.commit()
    return {"ok": True, "mean_fish_weight_kg": round(mean_fish, 4)}
