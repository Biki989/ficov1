"""Resource frames: versioned, frozen lists of eligible resources."""
import hashlib
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import get_current_user, require_roles
from ..core.errors import not_found
from ..db import get_db
from ..models import FrameMembership, Resource, ResourceFrame, ResourceStatus, User

router = APIRouter(prefix="/frames", tags=["frames"])

FRAME_ROLES = ("super_admin", "state_admin", "district_officer", "statistician")


class FrameIn(BaseModel):
    name: str = Field(max_length=160)
    definition_json: dict = Field(default_factory=dict)
    # keys: district_ids[], kinds[], intensities[], min_area_ha, max_area_ha


def _frame_query(definition: dict):
    q = select(Resource).where(Resource.status != ResourceStatus.archived.value)
    d = definition or {}
    if d.get("district_ids"):
        q = q.where(Resource.district_id.in_(d["district_ids"]))
    if d.get("kinds"):
        q = q.where(Resource.kind.in_(d["kinds"]))
    if d.get("intensities"):
        q = q.where(Resource.intensity.in_(d["intensities"]))
    if d.get("min_area_ha"):
        q = q.where(Resource.surface_area_ha >= d["min_area_ha"])
    if d.get("max_area_ha"):
        q = q.where(Resource.surface_area_ha <= d["max_area_ha"])
    return q


@router.get("")
def list_frames(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    frames = db.scalars(select(ResourceFrame).order_by(
        ResourceFrame.created_at.desc())).all()
    return [{
        "id": f.id, "name": f.name, "version_no": f.version_no, "status": f.status,
        "resource_count": f.resource_count, "frozen_at": f.frozen_at.isoformat() if f.frozen_at else None,
        "definition_json": f.definition_json, "frame_hash": f.frame_hash,
        "created_at": f.created_at.isoformat(),
    } for f in frames]


@router.post("", status_code=201)
def create_frame(payload: FrameIn, user: User = Depends(require_roles(*FRAME_ROLES)),
                 db: Session = Depends(get_db)):
    vno = (db.scalar(select(func.max(ResourceFrame.version_no)).where(
        ResourceFrame.name == payload.name)) or 0) + 1
    frame = ResourceFrame(name=payload.name, version_no=vno,
                          definition_json=payload.definition_json, status="draft")
    db.add(frame)
    db.flush()
    members = db.scalars(_frame_query(payload.definition_json)).all()
    for res in members:
        db.add(FrameMembership(frame_id=frame.id, resource_id=res.id))
    frame.resource_count = len(members)
    audit(db, actor=user, action="frame.create", entity_type="resource_frame",
          entity_id=frame.id, detail={"members": len(members)})
    db.commit()
    return {"id": frame.id, "resource_count": frame.resource_count, "version_no": vno}


@router.get("/{frame_id}")
def get_frame(frame_id: str, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    frame = db.get(ResourceFrame, frame_id)
    if frame is None:
        raise not_found()
    counts = db.execute(
        select(Resource.district_id, Resource.intensity, func.count(FrameMembership.id))
        .join(FrameMembership, FrameMembership.resource_id == Resource.id)
        .where(FrameMembership.frame_id == frame_id)
        .group_by(Resource.district_id, Resource.intensity)).all()
    strata = {}
    for district_id, intensity, count in counts:
        key = f"{district_id}|{intensity or 'unspecified'}"
        strata[key] = {"district_id": district_id, "intensity": intensity, "population_n": int(count)}
    return {"id": frame.id, "name": frame.name, "version_no": frame.version_no,
            "status": frame.status, "resource_count": frame.resource_count,
            "definition_json": frame.definition_json, "frame_hash": frame.frame_hash,
            "frozen_at": frame.frozen_at.isoformat() if frame.frozen_at else None,
            "strata": list(strata.values())}


@router.post("/{frame_id}/freeze")
def freeze_frame(frame_id: str, user: User = Depends(require_roles(*FRAME_ROLES)),
                 db: Session = Depends(get_db)):
    frame = db.get(ResourceFrame, frame_id)
    if frame is None:
        raise not_found()
    if frame.status == "frozen":
        raise HTTPException(409, "Frame already frozen")
    members = db.scalars(select(FrameMembership.resource_id).where(
        FrameMembership.frame_id == frame.id)).all()
    payload = {"frame_id": frame.id, "version": frame.version_no,
               "resource_count": frame.resource_count, "members": sorted(members)}
    frame.frame_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()).hexdigest()
    frame.status = "frozen"
    frame.frozen_at = datetime.now(timezone.utc)
    frame.frozen_by = user.id
    audit(db, actor=user, action="frame.freeze", entity_type="resource_frame",
          entity_id=frame.id, detail={"hash": frame.frame_hash})
    db.commit()
    return {"ok": True, "frame_hash": frame.frame_hash, "resource_count": frame.resource_count}
