"""Survey operations: cycles, visit assignments, questionnaires, responses.

Status transitions for visits:
  assigned → in_progress → submitted → approved
      ↘ nonresponse (with recorded reason)      assigned → cancelled
Transitions are validated server-side; supervisors may reopen submissions.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import (check_district_access, get_current_user,
                         require_district_access, require_roles)
from ..core.errors import AppError, Page, not_found, paginated
from ..db import get_db
from ..models import (NonresponseRecord, Notification, QuestionnaireVersion,
                      Resource, SampleSelection, SamplingDesign, SurveyAssignment,
                      SurveyCycle, SurveyResponse, User, VisitStatus)

router = APIRouter(prefix="/surveys", tags=["surveys"])

OFFICER_ROLES = ("super_admin", "state_admin", "district_officer", "statistician")
SURVEYOR_ROLES = ("field_surveyor", "verification_officer", "district_officer",
                  "super_admin", "state_admin")

VALID_TRANSITIONS = {
    "assigned": {"in_progress", "cancelled"},
    "in_progress": {"submitted", "nonresponse"},
    "submitted": {"approved"},
    "approved": set(),
    "nonresponse": set(),
    "cancelled": set(),
}


# ------------------------------------------------------------------ cycles

class CycleIn(BaseModel):
    name: str = Field(max_length=160)
    reporting_period: str = Field(max_length=20, examples=["2025-26"])
    period_start: str = Field(max_length=10)
    period_end: str = Field(max_length=10)
    frame_id: str | None = None


@router.post("/cycles", status_code=201)
def create_cycle(payload: CycleIn, user: User = Depends(require_roles(*OFFICER_ROLES)),
                 db: Session = Depends(get_db)):
    if payload.period_start > payload.period_end:
        raise AppError("INVALID_PERIOD", "period_start must precede period_end", 422)
    cycle = SurveyCycle(**payload.model_dump(), status="draft", created_by=user.id)
    db.add(cycle)
    audit(db, actor=user, action="cycle.create", entity_type="survey_cycle",
          entity_id=cycle.id, detail={"period": payload.reporting_period})
    db.commit()
    return {"id": cycle.id}


@router.get("/cycles")
def list_cycles(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cycles = db.scalars(select(SurveyCycle).order_by(SurveyCycle.created_at.desc())).all()
    out = []
    for c in cycles:
        n_assign = db.scalar(select(func.count(SurveyAssignment.id)).where(
            SurveyAssignment.cycle_id == c.id)) or 0
        done = db.scalar(select(func.count(SurveyAssignment.id)).where(
            SurveyAssignment.cycle_id == c.id,
            SurveyAssignment.status.in_(["approved", "submitted"]))) or 0
        out.append({"id": c.id, "name": c.name, "reporting_period": c.reporting_period,
                    "period_start": c.period_start, "period_end": c.period_end,
                    "status": c.status, "frame_id": c.frame_id,
                    "assignments": int(n_assign), "completed": int(done),
                    "completion_pct": round(100 * done / n_assign, 1) if n_assign else 0.0})
    return out


@router.post("/cycles/{cycle_id}/activate")
def activate_cycle(cycle_id: str, user: User = Depends(require_roles(*OFFICER_ROLES)),
                   db: Session = Depends(get_db)):
    cycle = db.get(SurveyCycle, cycle_id)
    if cycle is None:
        raise not_found()
    cycle.status = "active"
    audit(db, actor=user, action="cycle.activate", entity_type="survey_cycle", entity_id=cycle_id)
    db.commit()
    return {"ok": True}


# -------------------------------------------------------------- assignments

@router.get("/assignments")
def list_assignments(
    status: str | None = None,
    cycle_id: str | None = None,
    surveyor_id: str | None = None,
    district_id: str | None = None,
    mine_only: bool = False,
    page: int = 1,
    page_size: int = 25,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(SurveyAssignment, Resource).join(
        Resource, Resource.id == SurveyAssignment.resource_id)
    count_q = select(func.count(SurveyAssignment.id))
    conds = []
    if status:
        conds.append(SurveyAssignment.status == status)
    if cycle_id:
        conds.append(SurveyAssignment.cycle_id == cycle_id)
    if surveyor_id:
        conds.append(SurveyAssignment.surveyor_id == surveyor_id)
    if mine_only or user.role == "field_surveyor":
        conds.append(SurveyAssignment.surveyor_id == user.id)
    if district_id:
        if not require_district_access(user, district_id):
            return paginated([], 0, Page(page, page_size))
        conds.append(Resource.district_id == district_id)
    elif user.district_id and user.role in ("district_officer", "field_surveyor"):
        conds.append(Resource.district_id == user.district_id)
    if conds:
        q = q.where(*conds)
        count_q = count_q.where(*conds)
    total = db.scalar(count_q) or 0
    pg = Page(page, page_size)
    rows = db.execute(q.order_by(SurveyAssignment.created_at.desc())
                      .offset(pg.offset).limit(pg.page_size)).all()
    items = [{
        "id": a.id, "status": a.status, "resource_id": a.resource_id,
        "resource_code": r.resource_code, "resource_name": r.name,
        "district_id": r.district_id, "cycle_id": a.cycle_id,
        "surveyor_id": a.surveyor_id, "scheduled_for": a.scheduled_for,
        "visited_on": a.visited_on, "nonresponse_reason": a.nonresponse_reason,
        "priority": a.priority, "gps": [a.gps_lat, a.gps_lon] if a.gps_lat else None,
    } for a, r in rows]
    return paginated(items, int(total), pg)


class AssignIn(BaseModel):
    assignment_ids: list[str]
    surveyor_id: str | None = None
    scheduled_for: str | None = None
    priority: str | None = Field(default=None, pattern="^(high|normal|low)$")


@router.post("/assignments/assign")
def assign_surveyor(payload: AssignIn, user: User = Depends(require_roles(*OFFICER_ROLES)),
                    db: Session = Depends(get_db)):
    updated = []
    for aid in payload.assignment_ids:
        a = db.get(SurveyAssignment, aid)
        if a is None:
            continue
        r = db.get(Resource, a.resource_id)
        check_district_access(user, r.district_id if r else None)
        if payload.surveyor_id:
            surveyor = db.get(User, payload.surveyor_id)
            if surveyor is None or surveyor.role != "field_surveyor":
                raise AppError("INVALID_SURVEYOR", "Target user is not a field surveyor", 422)
            a.surveyor_id = payload.surveyor_id
            db.add(Notification(
                user_id=surveyor.id, kind="assignment",
                title="New survey visit assigned",
                body=f"Visit for resource {r.resource_code if r else a.resource_id} "
                     f"scheduled {payload.scheduled_for or 'unassigned date'}.",
                link="/field/visits"))
        if payload.scheduled_for:
            a.scheduled_for = payload.scheduled_for
        if payload.priority:
            a.priority = payload.priority
        updated.append(aid)
    audit(db, actor=user, action="survey.assigned",
          detail={"count": len(updated), "surveyor": payload.surveyor_id})
    db.commit()
    return {"updated": len(updated)}


class TransitionIn(BaseModel):
    to_status: str
    visited_on: str | None = None
    gps_lat: float | None = None
    gps_lon: float | None = None
    gps_accuracy_m: float | None = None
    nonresponse_reason: str | None = None
    note: str | None = None


@router.post("/assignments/{assignment_id}/transition")
def transition_assignment(assignment_id: str, payload: TransitionIn,
                          user: User = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    a = db.get(SurveyAssignment, assignment_id)
    if a is None:
        raise not_found()
    r = db.get(Resource, a.resource_id)
    allowed_scope = (a.surveyor_id == user.id) or user.role in OFFICER_ROLES
    if not allowed_scope:
        raise HTTPException(403, "Not your assignment")
    if r:
        check_district_access(user, r.district_id)
    if payload.to_status not in VALID_TRANSITIONS.get(a.status, set()):
        raise AppError("INVALID_TRANSITION",
                       f"Cannot move from {a.status} to {payload.to_status}", 409)
    if payload.to_status == "nonresponse" and not payload.nonresponse_reason:
        raise AppError("REASON_REQUIRED", "Nonresponse requires a recorded reason", 422)

    a.status = payload.to_status
    if payload.visited_on:
        a.visited_on = payload.visited_on
    if payload.gps_lat is not None and payload.gps_lon is not None:
        if r and abs(payload.gps_lat - r.latitude) > 0.02:
            pass  # GPS inconsistency handled by verification engine, not blocked here
        a.gps_lat, a.gps_lon = payload.gps_lat, payload.gps_lon
        a.gps_accuracy_m = payload.gps_accuracy_m
    if payload.to_status == "nonresponse":
        a.nonresponse_reason = payload.nonresponse_reason
        a.nonresponse_note = (payload.note or "")[:500]
        design = db.get(SamplingDesign, a.design_id)
        db.add(NonresponseRecord(design_id=a.design_id, resource_id=a.resource_id,
                                 assignment_id=a.id, category=payload.nonresponse_reason,
                                 note=payload.note, recorded_by=user.id))
    audit(db, actor=user, action="survey.transition", entity_type="survey_assignment",
          entity_id=a.id, detail={"to": payload.to_status})
    db.commit()
    return {"ok": True, "status": a.status}


@router.post("/assignments/{assignment_id}/reassign")
def reassign(assignment_id: str, surveyor_id: str,
             user: User = Depends(require_roles(*OFFICER_ROLES)),
             db: Session = Depends(get_db)):
    a = db.get(SurveyAssignment, assignment_id)
    if a is None:
        raise not_found()
    surveyor = db.get(User, surveyor_id)
    if surveyor is None or surveyor.role != "field_surveyor":
        raise AppError("INVALID_SURVEYOR", "Target user is not a field surveyor", 422)
    previous = a.surveyor_id
    a.surveyor_id = surveyor_id
    db.add(Notification(user_id=surveyor.id, kind="assignment",
                        title="Reassigned survey visit", body="A visit was reassigned to you.",
                        link="/field/visits"))
    audit(db, actor=user, action="survey.reassigned", entity_type="survey_assignment",
          entity_id=assignment_id, detail={"from": previous, "to": surveyor_id})
    db.commit()
    return {"ok": True}


@router.get("/workload")
def surveyor_workload(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(SurveyAssignment.surveyor_id, SurveyAssignment.status,
               func.count(SurveyAssignment.id))
        .where(SurveyAssignment.surveyor_id.isnot(None))
        .group_by(SurveyAssignment.surveyor_id, SurveyAssignment.status)).all()
    by_surveyor: dict = {}
    for sid, status, count in rows:
        e = by_surveyor.setdefault(sid, {"surveyor_id": sid, "counts": {}, "total": 0})
        e["counts"][status] = int(count)
        e["total"] += int(count)
    names = {u.id: u.full_name for u in db.scalars(
        select(User).where(User.id.in_(by_surveyor.keys())))}
    for sid, e in by_surveyor.items():
        e["surveyor_name"] = names.get(sid)
    return list(by_surveyor.values())


# ------------------------------------------------------------ questionnaires

class QuestionnaireIn(BaseModel):
    name: str = Field(max_length=120)
    kind: str = Field(max_length=40)
    definition_json: dict
    multilingual_json: dict = Field(default_factory=dict)


@router.get("/questionnaires")
def list_questionnaires(user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    rows = db.scalars(select(QuestionnaireVersion).order_by(
        QuestionnaireVersion.created_at.desc())).all()
    return [{"id": q.id, "name": q.name, "kind": q.kind, "version_no": q.version_no,
             "status": q.status,
             "sections": len(q.definition_json.get("sections", [])),
             "questions": sum(len(s.get("questions", []))
                              for s in q.definition_json.get("sections", []))}
            for q in rows]


@router.get("/questionnaires/{qid}")
def get_questionnaire(qid: str, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    q = db.get(QuestionnaireVersion, qid)
    if q is None:
        raise not_found()
    return {"id": q.id, "name": q.name, "kind": q.kind, "version_no": q.version_no,
            "status": q.status, "definition_json": q.definition_json,
            "multilingual_json": q.multilingual_json}


@router.post("/questionnaires/validate")
def validate_questionnaire(payload: QuestionnaireIn,
                           user: User = Depends(get_current_user)):
    """Structural validation without persisting (preview mode support)."""
    errors = []
    sections = payload.definition_json.get("sections")
    if not isinstance(sections, list) or not sections:
        errors.append("definition_json.sections must be a non-empty list")
    else:
        seen_ids = set()
        for si, section in enumerate(sections):
            if not section.get("title"):
                errors.append(f"section {si}: missing title")
            for qi, question in enumerate(section.get("questions", [])):
                qid = question.get("id")
                if not qid:
                    errors.append(f"section {si} question {qi}: missing id")
                elif qid in seen_ids:
                    errors.append(f"duplicate question id {qid}")
                seen_ids.add(qid)
                if question.get("type") not in ("text", "number", "single_choice",
                                                "multiple_choice", "date", "geo", "photo"):
                    errors.append(f"question {qid}: unsupported type")
                if question.get("type") == "number" and question.get("unit") is None:
                    errors.append(f"question {qid}: numeric question should declare unit")
                if question.get("conditional_on") and question["conditional_on"] not in seen_ids:
                    errors.append(f"question {qid}: conditional_on references later question")
    return {"valid": not errors, "errors": errors}


@router.post("/questionnaires", status_code=201)
def create_questionnaire(payload: QuestionnaireIn,
                         user: User = Depends(require_roles(*OFFICER_ROLES)),
                         db: Session = Depends(get_db)):
    check = validate_questionnaire(payload, user)
    if not check["valid"]:
        raise AppError("INVALID_QUESTIONNAIRE", "Validation failed", 422,
                       field_errors=check["errors"])
    vno = (db.scalar(select(func.max(QuestionnaireVersion.version_no)).where(
        QuestionnaireVersion.name == payload.name)) or 0) + 1
    q = QuestionnaireVersion(**payload.model_dump(), version_no=vno,
                             status="published", created_by=user.id)
    db.add(q)
    audit(db, actor=user, action="questionnaire.create", entity_type="questionnaire",
          entity_id=q.id)
    db.commit()
    return {"id": q.id, "version_no": vno}


# ---------------------------------------------------------------- responses

class ResponseIn(BaseModel):
    client_uid: str = Field(max_length=64)
    assignment_id: str
    answers_json: dict


def _validate_answers(definition: dict, answers: dict) -> list[str]:
    errors = []
    for section in definition.get("sections", []):
        for question in section.get("questions", []):
            qid, qtype = question.get("id"), question.get("type")
            val = answers.get(qid)
            conditional_visible = True
            if question.get("conditional_on"):
                cond_val = answers.get(question["conditional_on"])
                conditional_visible = cond_val is not None and cond_val in (
                    question.get("conditional_values") or [True])
            if conditional_visible and question.get("required") and val in (None, ""):
                errors.append(f"missing required answer: {qid}")
            if val is None:
                continue
            if qtype == "number" and not isinstance(val, (int, float)):
                errors.append(f"answer {qid} must be numeric")
            if qtype == "number" and isinstance(val, (int, float)):
                if question.get("min") is not None and val < question["min"]:
                    errors.append(f"answer {qid} below minimum")
                if question.get("max") is not None and val > question["max"]:
                    errors.append(f"answer {qid} above maximum")
            if qtype == "single_choice" and question.get("options") \
                    and val not in question["options"]:
                errors.append(f"answer {qid} not in options")
    return errors


@router.post("/responses", status_code=201)
def submit_response(payload: ResponseIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    assignment = db.get(SurveyAssignment, payload.assignment_id)
    if assignment is None:
        raise not_found()
    r = db.get(Resource, assignment.resource_id)
    check_district_access(user, r.district_id if r else None)
    if assignment.status not in ("in_progress", "submitted"):
        raise AppError("ASSIGNMENT_STATE", f"Visit is {assignment.status}", 409)

    qv_id = assignment.questionnaire_version_id
    if not qv_id:
        qv_id = db.scalar(select(QuestionnaireVersion.id).where(
            QuestionnaireVersion.kind == "baseline").limit(1))
    qv = db.get(QuestionnaireVersion, qv_id)
    if qv is None:
        raise AppError("NO_QUESTIONNAIRE", "No questionnaire configured", 422)

    errors = _validate_answers(qv.definition_json, payload.answers_json)
    if errors:
        raise AppError("ANSWER_VALIDATION", "Answers failed questionnaire validation",
                       422, field_errors=errors)

    existing = db.scalar(select(SurveyResponse).where(
        SurveyResponse.client_uid == payload.client_uid))
    if existing:
        # idempotent replay: identical client_uid returns the same record
        return {"id": existing.id, "duplicate": True, "status": existing.status}

    resp = SurveyResponse(client_uid=payload.client_uid, assignment_id=assignment.id,
                          questionnaire_version_id=qv.id, surveyor_id=user.id,
                          status="submitted", answers_json=payload.answers_json,
                          submitted_at=datetime.now(timezone.utc))
    db.add(resp)
    if assignment.status == "in_progress":
        assignment.status = "submitted"
    db.add(Notification(user_id=assignment.surveyor_id or user.id, kind="verification",
                        title="Response submitted",
                        body="Your survey response is awaiting review."))
    audit(db, actor=user, action="survey.response_submitted", entity_type="survey_response",
          entity_id=resp.id, detail={"assignment": assignment.id})
    db.commit()
    return {"id": resp.id, "status": resp.status}


class ResponseReviewIn(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|under_review)$")
    note: str | None = None


@router.post("/responses/{response_id}/review")
def review_response(response_id: str, payload: ResponseReviewIn,
                    user: User = Depends(require_roles(*OFFICER_ROLES)),
                    db: Session = Depends(get_db)):
    resp = db.get(SurveyResponse, response_id)
    if resp is None:
        raise not_found()
    resp.status = payload.decision
    resp.reviewed_by = user.id
    resp.review_note = (payload.note or "")[:400]
    if payload.decision == "approved":
        assignment = db.get(SurveyAssignment, resp.assignment_id)
        if assignment and assignment.status == "submitted":
            assignment.status = "approved"
    audit(db, actor=user, action="survey.response_reviewed", entity_type="survey_response",
          entity_id=response_id, detail={"decision": payload.decision})
    db.commit()
    return {"ok": True, "status": resp.status}
