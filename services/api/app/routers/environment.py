"""Environmental intelligence endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import check_district_access, get_current_user
from ..core.errors import not_found
from ..db import get_db
from ..models import BackgroundJob, Resource, User
from ..services import environment_adapters as env

router = APIRouter(prefix="/environment", tags=["environment"])


@router.get("/sources")
def sources(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"sources": env.list_sources(db),
            "note": "Only openly licensed, credential-free sources are enabled. "
                    "Satellite water-coverage (JRC GSW) requires a separate "
                    "raster pipeline; it is registered but not yet acquired."}


@router.post("/resources/{resource_id}/acquire")
def acquire(resource_id: str, date_from: str = "2025-06-01",
            date_to: str = "2025-08-31", immediate: bool = True,
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise not_found()
    check_district_access(user, resource.district_id)
    if immediate:
        report = env.acquire_for_resource(db, resource, date_from, date_to, actor=user)
        audit(db, actor=user, action="environment.acquire", entity_type="resource",
              entity_id=resource_id, detail={"report": report["sources"]})
        db.commit()
        return report
    db.add(BackgroundJob(kind="environment", payload_json={
        "resource_id": resource_id, "date_from": date_from, "date_to": date_to}))
    db.commit()
    return {"queued": True}


@router.get("/resources/{resource_id}/observations")
def observations(resource_id: str, variable: str | None = None,
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise not_found()
    check_district_access(user, resource.district_id)
    rows = env.observations_for_resource(db, resource_id, variable)
    freshness = {}
    for row in rows:
        f = freshness.setdefault(row["variable"], {"latest": row["obs_date"],
                                                   "source": row["source_key"],
                                                   "kind": row["obs_kind"]})
        if row["obs_date"] > f["latest"]:
            f["latest"] = row["obs_date"]
    return {"resource_id": resource_id, "observations": rows, "freshness": freshness}
