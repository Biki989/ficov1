"""Harvest management: event-level production records.

Production is recorded per event (partial or complete harvests), with species
lines and dispositions (sales, self-consumption, ...). Weights are canonical
kilograms. Stocking transfers are recorded on the stocking side and are never
counted as production — preventing double counting (mandate §8.7).

Idempotency: every submission carries a client-generated `client_uid`; a
replayed UID returns the original record instead of creating a duplicate.
Possible duplicates (same resource, nearby date, similar weight) raise a
verification task for human review — they are never silently merged.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import check_district_access, get_current_user
from ..core.errors import AppError, Page, not_found, paginated
from ..db import get_db
from ..models import (Disposition, EvidenceFile, HarvestEvent, HarvestLine,
                      Notification, Resource, Species, User, VerificationTask,
                      VerificationTaskKind)

router = APIRouter(prefix="/harvest", tags=["harvest"])


class DispositionIn(BaseModel):
    disposition: Disposition
    weight_kg: float = Field(gt=0)
    price_inr_per_kg: float | None = Field(default=None, ge=0)
    buyer: str | None = Field(default=None, max_length=160)


class HarvestLineIn(BaseModel):
    species_id: str
    weight_kg: float = Field(gt=0, le=1_000_000)
    avg_length_cm: float | None = Field(default=None, gt=0, le=300)
    sample_count: int | None = Field(default=None, ge=0)
    dispositions: list[DispositionIn] = Field(default_factory=list)


class HarvestIn(BaseModel):
    client_uid: str = Field(max_length=64)
    resource_id: str
    event_type: str = Field(pattern="^(partial|complete)$")
    harvest_date: str = Field(max_length=10)
    measurement_method: str = Field(pattern="^(measured_scale|farmer_reported|"
                                           "surveyor_observed|sample_weighing)$")
    lines: list[HarvestLineIn] = Field(min_length=1)
    note: str | None = Field(default=None, max_length=500)
    total_value_inr: float | None = Field(default=None, ge=0)


def _summarize(event: HarvestEvent, db: Session) -> dict:
    lines = db.scalars(select(HarvestLine).where(HarvestLine.event_id == event.id)).all()
    species_map = {s.id: s.name_english for s in
                   db.scalars(select(Species)).all()}
    return {
        "id": event.id, "client_uid": event.client_uid,
        "resource_id": event.resource_id, "event_type": event.event_type,
        "harvest_date": event.harvest_date,
        "measurement_method": event.measurement_method,
        "status": event.status, "revision": event.revision,
        "total_weight_kg": event.total_weight_kg,
        "total_value_inr": event.total_value_inr,
        "recorded_via": event.recorded_via,
        "note": event.note,
        "lines": [{"id": ln.id, "species_id": ln.species_id,
                   "species_name": species_map.get(ln.species_id),
                   "weight_kg": ln.weight_kg, "avg_length_cm": ln.avg_length_cm,
                   "sample_count": ln.sample_count, "dispositions": ln.dispositions}
                  for ln in lines],
        "created_at": event.created_at.isoformat(),
    }


def _sum_dispositions(lines: list[HarvestLineIn]) -> dict[str, float]:
    out: dict[str, float] = {}
    for line in lines:
        for d in line.dispositions:
            out[d.disposition.value] = out.get(d.disposition.value, 0.0) + d.weight_kg
    return out


def _find_potential_duplicate(db: Session, resource_id: str, harvest_date: str,
                              total_kg: float, exclude_uid: str) -> HarvestEvent | None:
    """Same resource within ±3 days with similar weight (±15%)."""
    year, month, day = map(int, harvest_date.split("-"))
    from datetime import date, timedelta
    d0 = date(year, month, day)
    candidates = db.scalars(select(HarvestEvent).where(
        HarvestEvent.resource_id == resource_id,
        HarvestEvent.client_uid != exclude_uid)).all()
    for c in candidates:
        try:
            cdate = date(*map(int, c.harvest_date.split("-")))
        except ValueError:
            continue
        if abs((cdate - d0).days) <= 3 and c.total_weight_kg > 0 and total_kg > 0:
            ratio = min(c.total_weight_kg, total_kg) / max(c.total_weight_kg, total_kg)
            if ratio >= 0.85:
                return c
    return None


@router.post("", status_code=201)
def record_harvest(payload: HarvestIn, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    resource = db.get(Resource, payload.resource_id)
    if resource is None:
        raise not_found()
    check_district_access(user, resource.district_id)

    # Idempotency: replayed client_uid returns the original record.
    existing = db.scalar(select(HarvestEvent).where(
        HarvestEvent.client_uid == payload.client_uid))
    if existing:
        return {"id": existing.id, "duplicate": True, "event": _summarize(existing, db)}

    total = float(sum(ln.weight_kg for ln in payload.lines))
    event = HarvestEvent(
        client_uid=payload.client_uid, resource_id=payload.resource_id,
        event_type=payload.event_type, harvest_date=payload.harvest_date,
        measurement_method=payload.measurement_method,
        recorded_by_user_id=user.id,
        recorded_via="farmer" if user.role == "farmer" else "survey",
        total_weight_kg=total, note=payload.note,
        total_value_inr=payload.total_value_inr if payload.total_value_inr is not None
        else _value_from_lines(payload.lines),
    )
    db.add(event)
    db.flush()

    species_ids = {s.id for s in db.scalars(select(Species))}
    for ln in payload.lines:
        if ln.species_id not in species_ids:
            raise AppError("UNKNOWN_SPECIES", f"species {ln.species_id} not registered", 422)
        disp_sum = sum(d.weight_kg for d in ln.dispositions)
        if ln.dispositions and disp_sum > ln.weight_kg + 1e-6:
            raise AppError("DISPOSITION_MISMATCH",
                           "disposition weights exceed line weight", 422)
        db.add(HarvestLine(
            event_id=event.id, species_id=ln.species_id, weight_kg=ln.weight_kg,
            avg_length_cm=ln.avg_length_cm, sample_count=ln.sample_count,
            dispositions=[d.model_dump(mode="json") for d in ln.dispositions]))

    # Duplicate detection → human review (never auto-merge / auto-reject).
    dup = _find_potential_duplicate(db, payload.resource_id, payload.harvest_date,
                                    total, payload.client_uid)
    if dup:
        db.add(VerificationTask(
            kind=VerificationTaskKind.duplicate_check.value,
            entity_type="harvest_event", entity_id=event.id,
            reason=f"Similar to event {dup.id}: same resource within 3 days, "
                   f"weights {dup.total_weight_kg:.1f}kg vs {total:.1f}kg."))
    # Unusual value flag: > 25,000 kg/ha-day is implausible for a pond event.
    area = resource.surface_area_ha or 0
    if area > 0 and total / area > 25000:
        db.add(VerificationTask(
            kind=VerificationTaskKind.outlier.value, entity_type="harvest_event",
            entity_id=event.id, anomaly_score=min(1.0, total / area / 50000),
            reason=f"Production intensity {total / area:.0f} kg/ha for a single event "
                   "is implausible; manual review required."))
    if payload.measurement_method == "farmer_reported":
        db.add(VerificationTask(
            kind=VerificationTaskKind.missing_measurement.value,
            entity_type="harvest_event", entity_id=event.id,
            reason="Farmer-reported without scale measurement; sample weighing "
                   "recommended at next visit."))

    audit(db, actor=user, action="harvest.recorded", entity_type="harvest_event",
          entity_id=event.id,
          detail={"resource": resource.resource_code, "kg": total,
                  "duplicate_flag": bool(dup)})
    db.commit()
    return {"id": event.id, "event": _summarize(event, db), "duplicate_flag": bool(dup)}


def _value_from_lines(lines: list[HarvestLineIn]) -> float | None:
    val = 0.0
    any_price = False
    for ln in lines:
        for d in ln.dispositions:
            if d.price_inr_per_kg is not None:
                any_price = True
                val += d.weight_kg * d.price_inr_per_kg
    return val if any_price else None


@router.get("")
def list_harvests(
    resource_id: str | None = None,
    district_id: str | None = None,
    species_id: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    page_size: int = 25,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role == "farmer":
        # farmers see only their own resources' events
        from ..models import FarmerProfile
        own = select(Resource.id).where(Resource.farmer_id.in_(
            select(FarmerProfile.id).where(FarmerProfile.user_id == user.id)))
        conds = [HarvestEvent.resource_id.in_(own)]
    else:
        conds = []
        if district_id:
            check_district_access(user, district_id)
            conds.append(HarvestEvent.resource_id.in_(
                select(Resource.id).where(Resource.district_id == district_id)))
    if resource_id:
        conds.append(HarvestEvent.resource_id == resource_id)
    if date_from:
        conds.append(HarvestEvent.harvest_date >= date_from)
    if date_to:
        conds.append(HarvestEvent.harvest_date <= date_to)
    q = select(HarvestEvent)
    count_q = select(func.count(HarvestEvent.id))
    if species_id:
        q = q.join(HarvestLine).where(HarvestLine.species_id == species_id)
        count_q = count_q.select_from(HarvestEvent).join(HarvestLine).where(
            HarvestLine.species_id == species_id)
    if conds:
        q = q.where(*conds)
        count_q = count_q.where(*conds)
    total = db.scalar(count_q) or 0
    pg = Page(page, page_size)
    events = db.scalars(q.order_by(HarvestEvent.harvest_date.desc())
                        .offset(pg.offset).limit(pg.page_size)).all()
    return paginated([_summarize(e, db) for e in events], int(total), pg)


@router.get("/{event_id}")
def get_harvest(event_id: str, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    event = db.get(HarvestEvent, event_id)
    if event is None:
        raise not_found()
    r = db.get(Resource, event.resource_id)
    if user.role == "farmer":
        from ..models import FarmerProfile
        profile = db.get(FarmerProfile, r.farmer_id) if r and r.farmer_id else None
        if profile is None or profile.user_id != user.id:
            raise HTTPException(403, "Not your record")
    if r:
        check_district_access(user, r.district_id)
    evidence = db.scalars(select(EvidenceFile).where(
        EvidenceFile.entity_type == "harvest_event", EvidenceFile.entity_id == event_id)).all()
    out = _summarize(event, db)
    out["evidence"] = [{"id": e.id, "filename": e.filename, "size_bytes": e.size_bytes}
                       for e in evidence]
    return out


class CorrectionIn(BaseModel):
    note: str = Field(min_length=5, max_length=500)


@router.post("/{event_id}/correction-request")
def request_correction(event_id: str, payload: CorrectionIn,
                       user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Human-controlled correction workflow: opens a verification task."""
    event = db.get(HarvestEvent, event_id)
    if event is None:
        raise not_found()
    db.add(VerificationTask(
        kind=VerificationTaskKind.missing_measurement.value,
        entity_type="harvest_event", entity_id=event_id,
        reason=f"Correction requested by {user.role}: {payload.note}"))
    audit(db, actor=user, action="harvest.correction_requested",
          entity_type="harvest_event", entity_id=event_id, detail={"note": payload.note})
    db.commit()
    return {"ok": True}
