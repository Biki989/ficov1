"""Reference-data endpoints: regions, species, enumerations, health."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import __version__
from ..core.deps import get_current_user
from ..db import get_db
from ..models import Region, Species, User

router = APIRouter(tags=["meta"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "fico-api", "version": __version__}


@router.get("/regions")
def regions(level: str | None = None, db: Session = Depends(get_db)):
    q = select(Region).order_by(Region.level, Region.name)
    if level:
        q = q.where(Region.level == level)
    return [{"id": r.id, "level": r.level, "name": r.name, "code": r.code,
             "parent_id": r.parent_id, "is_synthetic": r.is_synthetic,
             "centroid": [r.centroid_lat, r.centroid_lon] if r.centroid_lat else None}
            for r in db.scalars(q)]


@router.get("/species")
def species_list(db: Session = Depends(get_db)):
    return [{"id": s.id, "code": s.code, "name_english": s.name_english,
             "name_assamese": s.name_assamese, "name_scientific": s.name_scientific}
            for s in db.scalars(select(Species).order_by(Species.name_english))]


@router.get("/vocab")
def vocab(user: User = Depends(get_current_user)):
    from ..models import (Disposition, FarmingIntensity, HarvestEventType,
                          MeasurementMethod, OwnershipCategory, ResourceKind,
                          ResourceStatus, UserRole, VerificationStatus, VisitStatus,
                          WaterSource)
    def vals(enum_cls):
        return [{"value": e.value, "label": e.value.replace("_", " ")} for e in enum_cls]
    return {
        "roles": vals(UserRole),
        "resource_kinds": vals(ResourceKind),
        "resource_status": vals(ResourceStatus),
        "farming_intensity": vals(FarmingIntensity),
        "water_source": vals(WaterSource),
        "ownership": vals(OwnershipCategory),
        "harvest_event_type": vals(HarvestEventType),
        "measurement_method": vals(MeasurementMethod),
        "disposition": vals(Disposition),
        "visit_status": vals(VisitStatus),
        "verification_status": vals(VerificationStatus),
    }
