"""Offline synchronisation endpoints for FICO Field.

Contract with the mobile client (IndexedDB outbox):
* Every record carries a client-generated unique `client_uid` and a revision.
* `POST /sync/observations` is idempotent: replaying the same client_uid with
  the same payload hash returns the original result; the same uid with a
  different payload is rejected (409 PAYLOAD_MISMATCH).
* `POST /sync/bundle` returns the surveyor's assigned visits + questionnaires
  + species reference for offline use, with an expiry timestamp.
* Conflicts surface as 409 CONFLICT with the server copy for manual resolution.
"""
import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import get_current_user
from ..core.errors import AppError, not_found
from ..db import get_db
from ..models import (HarvestEvent, HarvestLine, QuestionnaireVersion, Resource,
                      SampleSelection, Species, SurveyAssignment, SyncEvent, User)

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/bundle")
def sync_bundle(device_info: str | None = None,
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Offline bundle: assigned visits, resource snapshots, questionnaires."""
    if user.role not in ("field_surveyor", "verification_officer", "district_officer"):
        raise HTTPException(403, "Bundle is for field accounts")
    assignments = db.scalars(select(SurveyAssignment).where(
        SurveyAssignment.surveyor_id == user.id,
        SurveyAssignment.status.in_(["assigned", "in_progress"]))).all()
    resource_ids = [a.resource_id for a in assignments]
    resources = {r.id: r for r in db.scalars(select(Resource).where(
        Resource.id.in_(resource_ids)))} if resource_ids else {}
    questionnaires = db.scalars(select(QuestionnaireVersion).where(
        QuestionnaireVersion.status == "published")).all()
    species = db.scalars(select(Species)).all()
    selections = db.scalars(select(SampleSelection).where(
        SampleSelection.resource_id.in_(resource_ids))) if resource_ids else []

    audit(db, actor=user, action="sync.bundle", detail={"visits": len(assignments)})
    db.commit()
    return {
        "generated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "expires_hours": 72,
        "device_info": device_info,
        "visits": [{
            "id": a.id, "status": a.status, "resource_id": a.resource_id,
            "cycle_id": a.cycle_id, "scheduled_for": a.scheduled_for,
            "resource": {
                "id": r.id, "resource_code": r.resource_code, "kind": r.kind,
                "name": r.name, "latitude": r.latitude, "longitude": r.longitude,
                "surface_area_ha": r.surface_area_ha, "intensity": r.intensity,
                "species_json": r.species_json,
            } if (r := resources.get(a.resource_id)) else None,
            "sampling": {"inclusion_probability": s.inclusion_probability,
                         "sampling_weight": s.sampling_weight,
                         "stratum_label": s.stratum_label}
            if (s := next((x for x in selections if x.resource_id == a.resource_id), None))
            else None,
        } for a in assignments],
        "questionnaires": [{"id": q.id, "kind": q.kind, "name": q.name,
                            "definition_json": q.definition_json,
                            "multilingual_json": q.multilingual_json}
                           for q in questionnaires],
        "species": [{"id": s.id, "code": s.code, "name_english": s.name_english,
                     "name_assamese": s.name_assamese} for s in species],
    }


class SyncObservationIn(BaseModel):
    client_uid: str = Field(max_length=64)
    entity_type: str = Field(pattern="^(survey_response|harvest_event|nonresponse|stocking|feeding)$")
    payload: dict
    revision: int = Field(default=1, ge=1)


@router.post("/observations")
def sync_observations(payload: SyncObservationIn, request: Request,
                      user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    payload_hash = hashlib.sha256(json.dumps(
        payload.payload, sort_keys=True, default=str).encode()).hexdigest()

    existing = db.scalar(select(SyncEvent).where(SyncEvent.client_uid == payload.client_uid))
    if existing:
        if existing.payload_hash != payload_hash:
            raise AppError("PAYLOAD_MISMATCH",
                           "client_uid already used with a different payload", 409)
        return {"status": existing.status, "entity_id": existing.result_entity_id,
                "duplicate": True}

    entity_id = None
    if payload.entity_type == "harvest_event":
        entity_id = _accept_harvest(db, user, payload.payload)
    elif payload.entity_type == "survey_response":
        entity_id = _accept_survey_response(db, user, payload)
    elif payload.entity_type == "nonresponse":
        entity_id = _accept_nonresponse(db, user, payload.payload)
    elif payload.entity_type in ("stocking", "feeding"):
        entity_id = _accept_diary(db, user, payload.entity_type, payload.payload)
    else:  # pragma: no cover - pattern-guarded
        raise AppError("UNSUPPORTED", "entity_type not accepted", 422)

    db.add(SyncEvent(client_uid=payload.client_uid, user_id=user.id,
                     entity_type=payload.entity_type, payload_hash=payload_hash,
                     result_entity_id=entity_id,
                     device_info=(request.headers.get("user-agent") or "")[:190]))
    audit(db, actor=user, action="sync.observation_accepted",
          entity_type=payload.entity_type, entity_id=entity_id)
    db.commit()
    return {"status": "accepted", "entity_id": entity_id, "duplicate": False}


def _accept_harvest(db: Session, user: User, data: dict) -> str:
    from .harvest import HarvestIn, record_harvest
    try:
        parsed = HarvestIn(**data)
    except Exception as exc:
        raise AppError("VALIDATION", f"harvest payload invalid: {exc}", 422)
    from fastapi import Request as _R
    result = record_harvest(parsed, user=user, db=db)
    return result["id"]


def _accept_survey_response(db: Session, user: User, payload: SyncObservationIn) -> str:
    from .surveys import ResponseIn, submit_response
    parsed = ResponseIn(client_uid=payload.client_uid,
                        assignment_id=payload.payload.get("assignment_id"),
                        answers_json=payload.payload.get("answers_json", {}))
    result = submit_response(parsed, user=user, db=db)
    return result["id"]


def _accept_nonresponse(db: Session, user: User, data: dict) -> str:
    assignment = db.get(SurveyAssignment, data.get("assignment_id"))
    if assignment is None:
        raise not_found()
    from .surveys import TransitionIn, transition_assignment
    parsed = TransitionIn(to_status="nonresponse",
                          nonresponse_reason=data.get("reason", "other"),
                          note=data.get("note"))
    transition_assignment(assignment.id, parsed, user=user, db=db)
    return assignment.id


def _accept_diary(db: Session, user: User, kind: str, data: dict) -> str:
    from ..models import FeedingRecord, StockingEvent
    resource = db.get(Resource, data.get("resource_id"))
    if resource is None:
        raise not_found()
    if kind == "stocking":
        row = StockingEvent(client_uid=data["client_uid"], resource_id=resource.id,
                            species_id=data["species_id"], stocked_on=data["stocked_on"],
                            seed_count=int(data["seed_count"]),
                            avg_seed_weight_g=data.get("avg_seed_weight_g"),
                            recorded_by=user.id, is_transfer_in=bool(
                                data.get("is_transfer_in", False)),
                            note=data.get("note"))
    else:
        row = FeedingRecord(client_uid=data["client_uid"], resource_id=resource.id,
                            fed_on=data["fed_on"], feed_type=data.get("feed_type"),
                            feed_quantity_kg=data.get("feed_quantity_kg"),
                            recorded_by=user.id)
    db.add(row)
    db.flush()
    return row.id


@router.post("/resolve-conflict")
def resolve_conflict(client_uid: str, keep: str, payload: dict | None = None,
                     user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """Manual conflict resolution: `keep` is 'client' or 'server'."""
    event = db.scalar(select(SyncEvent).where(SyncEvent.client_uid == client_uid))
    if event is None:
        raise not_found()
    if event.user_id != user.id:
        raise HTTPException(403, "Not your submission")
    event.status = "resolved"
    event.result_entity_id = event.result_entity_id if keep == "server" else None
    audit(db, actor=user, action="sync.conflict_resolved",
          detail={"client_uid": client_uid, "keep": keep})
    db.commit()
    return {"ok": True}
