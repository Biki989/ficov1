"""Resource registry: ponds & tanks CRUD, version history, imports, coverage."""
import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import check_district_access, get_current_user
from ..core.errors import AppError, Page, not_found, paginated
from ..db import get_db
from ..models import (FrameMembership, ImportRecord, Resource, ResourceFrame,
                      ResourceStatus, ResourceVersion, SurveyAssignment, User)

router = APIRouter(prefix="/resources", tags=["resources"])

EDITOR_ROLES = ("super_admin", "state_admin", "district_officer", "field_surveyor")


def _can_edit(user: User) -> bool:
    return user.role in EDITOR_ROLES


def _scoped_query(user: User, db: Session):
    q = select(Resource).where(Resource.status != ResourceStatus.archived.value)
    if user.role in ("district_officer", "field_surveyor", "verification_officer") \
            and user.district_id:
        q = q.where(Resource.district_id == user.district_id)
    if user.role == "farmer":
        from ..models import FarmerProfile
        q = q.where(Resource.farmer_id.in_(
            select(FarmerProfile.id).where(FarmerProfile.user_id == user.id)))
    return q


class ResourceIn(BaseModel):
    kind: str = Field(pattern="^(pond|tank)$")
    name: str | None = Field(default=None, max_length=160)
    district_id: str
    block_id: str | None = None
    village_id: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    boundary_geojson: dict | None = None
    surface_area_ha: float = Field(gt=0, le=10000)
    avg_depth_m: float | None = Field(default=None, gt=0, le=50)
    water_source: str | None = Field(default=None, max_length=20)
    ownership: str | None = Field(default=None, max_length=30)
    intensity: str | None = Field(default=None, max_length=20)
    species_json: list[str] = Field(default_factory=list)
    stocking_density_per_ha: float | None = Field(default=None, ge=0)
    feed_practice: str | None = Field(default=None, max_length=120)
    farmer_id: str | None = None
    farm_id: str | None = None


def _snapshot(res: Resource) -> dict:
    return {
        "kind": res.kind, "name": res.name, "district_id": res.district_id,
        "block_id": res.block_id, "village_id": res.village_id,
        "latitude": res.latitude, "longitude": res.longitude,
        "surface_area_ha": res.surface_area_ha, "avg_depth_m": res.avg_depth_m,
        "water_source": res.water_source, "ownership": res.ownership,
        "intensity": res.intensity, "species_json": res.species_json,
        "stocking_density_per_ha": res.stocking_density_per_ha,
        "feed_practice": res.feed_practice, "status": res.status,
    }


def _next_code(db: Session) -> str:
    n = db.scalar(select(func.count(Resource.id))) or 0
    return f"AS-{n + 1:06d}"


def _create_version(db: Session, res: Resource, user: User | None, action: str, note: str):
    vno = (db.scalar(select(func.max(ResourceVersion.version_no)).where(
        ResourceVersion.resource_id == res.id)) or 0) + 1
    db.add(ResourceVersion(
        resource_id=res.id, version_no=vno, changed_by=user.id if user else None,
        change_note=note[:300], snapshot_json=_snapshot(res), action=action))


@router.get("")
def list_resources(
    request: Request,
    q: str | None = None,
    district_id: str | None = None,
    kind: str | None = None,
    intensity: str | None = None,
    status: str | None = None,
    min_area: float | None = Query(default=None, ge=0),
    max_area: float | None = Query(default=None, ge=0),
    page: int = 1,
    page_size: int = 25,
    sort: str = "created_desc",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if district_id:
        check_district_access(user, district_id)
    query = _scoped_query(user, db)
    if q:
        like = f"%{q}%"
        query = query.where(or_(Resource.resource_code.ilike(like),
                                Resource.name.ilike(like)))
    if district_id:
        query = query.where(Resource.district_id == district_id)
    if kind:
        query = query.where(Resource.kind == kind)
    if intensity:
        query = query.where(Resource.intensity == intensity)
    if status:
        query = query.where(Resource.status == status)
    if min_area is not None:
        query = query.where(Resource.surface_area_ha >= min_area)
    if max_area is not None:
        query = query.where(Resource.surface_area_ha <= max_area)

    order = {"created_desc": Resource.created_at.desc(),
             "area_desc": Resource.surface_area_ha.desc(),
             "area_asc": Resource.surface_area_ha.asc(),
             "code": Resource.resource_code.asc()}.get(sort, Resource.created_at.desc())
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(order).offset(Page(page, page_size).offset)
                      .limit(Page(page, page_size).page_size)).all()
    pg = Page(page, page_size)
    items = [{
        "id": r.id, "resource_code": r.resource_code, "kind": r.kind, "name": r.name,
        "district_id": r.district_id, "status": r.status,
        "latitude": r.latitude, "longitude": r.longitude,
        "surface_area_ha": r.surface_area_ha, "intensity": r.intensity,
        "ownership": r.ownership, "water_source": r.water_source,
        "species_json": r.species_json, "is_synthetic": r.is_synthetic,
        "farmer_id": r.farmer_id,
    } for r in rows]
    audit(db, actor=user, action="resources.list", detail={"count": len(items)})
    db.commit()
    return paginated(items, int(total), pg)


@router.post("", status_code=201)
def create_resource(payload: ResourceIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not _can_edit(user):
        raise HTTPException(403, "Insufficient role")
    check_district_access(user, payload.district_id)
    res = Resource(**payload.model_dump(), resource_code=_next_code(db),
                   status=ResourceStatus.registered.value,
                   is_synthetic=False)
    db.add(res)
    db.flush()
    _create_version(db, res, user, "create", "Initial registration")
    audit(db, actor=user, action="resource.create", entity_type="resource",
          entity_id=res.id, detail={"code": res.resource_code})
    db.commit()
    return {"id": res.id, "resource_code": res.resource_code}


@router.get("/{resource_id}")
def get_resource(resource_id: str, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    res = db.get(Resource, resource_id)
    if res is None:
        raise not_found()
    check_district_access(user, res.district_id)
    versions = db.scalars(select(ResourceVersion).where(
        ResourceVersion.resource_id == res.id).order_by(ResourceVersion.version_no.desc())).all()
    assignments = db.scalars(select(SurveyAssignment).where(
        SurveyAssignment.resource_id == res.id).order_by(
        SurveyAssignment.created_at.desc()).limit(20)).all()
    return {
        **_snapshot(res),
        "id": res.id, "resource_code": res.resource_code,
        "boundary_geojson": res.boundary_geojson, "photo_urls": res.photo_urls,
        "farmer_id": res.farmer_id, "farm_id": res.farm_id,
        "is_synthetic": res.is_synthetic, "status": res.status,
        "archived_at": res.archived_at,
        "versions": [{"version_no": v.version_no, "action": v.action,
                      "change_note": v.change_note, "changed_by": v.changed_by,
                      "created_at": v.created_at.isoformat(), "snapshot": v.snapshot_json}
                     for v in versions],
        "survey_history": [{"id": a.id, "status": a.status, "scheduled_for": a.scheduled_for,
                            "visited_on": a.visited_on, "cycle_id": a.cycle_id}
                           for a in assignments],
    }


@router.patch("/{resource_id}")
def update_resource(resource_id: str, payload: ResourceIn,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not _can_edit(user):
        raise HTTPException(403, "Insufficient role")
    res = db.get(Resource, resource_id)
    if res is None:
        raise not_found()
    check_district_access(user, res.district_id)
    changes = []
    data = payload.model_dump()
    for key, val in data.items():
        old = getattr(res, key)
        if val != old:
            setattr(res, key, val)
            changes.append(key)
    if changes:
        _create_version(db, res, user, "update", f"Updated: {', '.join(changes)}")
        audit(db, actor=user, action="resource.update", entity_type="resource",
              entity_id=res.id, detail={"fields": changes})
        db.commit()
    return {"id": res.id, "changed": changes}


@router.post("/{resource_id}/archive")
def archive_resource(resource_id: str, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    if user.role not in ("super_admin", "state_admin", "district_officer"):
        raise HTTPException(403, "Insufficient role")
    res = db.get(Resource, resource_id)
    if res is None:
        raise not_found()
    check_district_access(user, res.district_id)
    res.status = ResourceStatus.archived.value
    res.archived_at = datetime.now(timezone.utc)
    _create_version(db, res, user, "archive", "Archived")
    audit(db, actor=user, action="resource.archive", entity_type="resource", entity_id=res.id)
    db.commit()
    return {"ok": True}


@router.post("/{resource_id}/verify")
def verify_resource(resource_id: str, note: str = "",
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role not in ("super_admin", "state_admin", "district_officer",
                         "verification_officer"):
        raise HTTPException(403, "Insufficient role")
    res = db.get(Resource, resource_id)
    if res is None:
        raise not_found()
    check_district_access(user, res.district_id)
    res.status = ResourceStatus.verified.value
    _create_version(db, res, user, "verify", note[:300] or "Field verification confirmed")
    audit(db, actor=user, action="resource.verify", entity_type="resource", entity_id=res.id)
    db.commit()
    return {"ok": True, "status": res.status}


@router.get("/{resource_id}/versions")
def resource_versions(resource_id: str, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    res = db.get(Resource, resource_id)
    if res is None:
        raise not_found()
    check_district_access(user, res.district_id)
    versions = db.scalars(select(ResourceVersion).where(
        ResourceVersion.resource_id == resource_id).order_by(
        ResourceVersion.version_no.desc())).all()
    return [{"version_no": v.version_no, "action": v.action, "note": v.change_note,
             "snapshot": v.snapshot_json, "created_at": v.created_at.isoformat()}
            for v in versions]


REQUIRED_IMPORT_COLS = ["resource_code", "kind", "district_code", "latitude", "longitude",
                        "surface_area_ha"]


@router.post("/import")
async def import_resources(file: UploadFile = File(...), kind_hint: str = "csv",
                           user: User = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    """CSV import: resource_code,kind,district_code,latitude,longitude,surface_area_ha[,name,...]

    Rows are validated; duplicates by resource_code are skipped and reported.
    """
    if not _can_edit(user):
        raise HTTPException(403, "Insufficient role")
    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise AppError("FILE_TOO_LARGE", "Import file must be under 5 MB", 413)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AppError("ENCODING", "File must be UTF-8", 400)

    reader = csv.DictReader(io.StringIO(text))
    errors, imported, skipped = [], 0, 0
    from ..models import Region as RegionModel
    districts = {r.code: r.id for r in db.scalars(select(RegionModel)).all()}
    seen_codes: set[str] = set()

    for i, row in enumerate(reader, start=2):
        missing = [c for c in REQUIRED_IMPORT_COLS if not (row.get(c) or "").strip()]
        if missing:
            errors.append({"row": i, "error": f"missing columns: {missing}"})
            skipped += 1
            continue
        code = row["resource_code"].strip()
        # session has autoflush disabled: check both pending and stored codes
        if code in seen_codes or db.scalar(select(func.count(Resource.id)).where(
                Resource.resource_code == code)):
            errors.append({"row": i, "error": f"duplicate resource_code {code}"})
            skipped += 1
            continue
        district_id = districts.get(row["district_code"].strip())
        if not district_id:
            errors.append({"row": i, "error": f"unknown district_code {row['district_code']}"})
            skipped += 1
            continue
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
            area = float(row["surface_area_ha"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180 and 0 < area <= 10000):
                raise ValueError("range")
        except ValueError:
            errors.append({"row": i, "error": "invalid numeric values"})
            skipped += 1
            continue
        rkind = row["kind"].strip().lower()
        if rkind not in ("pond", "tank"):
            errors.append({"row": i, "error": f"invalid kind {rkind}"})
            skipped += 1
            continue
        db.add(Resource(
            resource_code=code, kind=rkind, district_id=district_id,
            latitude=lat, longitude=lon, surface_area_ha=area,
            name=(row.get("name") or "").strip() or None,
            intensity=(row.get("intensity") or "").strip() or None,
            ownership=(row.get("ownership") or "").strip() or None,
            status=ResourceStatus.registered.value,
        ))
        seen_codes.add(code)
        imported += 1

    db.add(ImportRecord(kind=kind_hint, filename=file.filename or "upload",
                        total_rows=imported + skipped, imported_rows=imported,
                        skipped_rows=skipped, errors_json=errors[:100], imported_by=user.id))
    audit(db, actor=user, action="resources.import",
          detail={"imported": imported, "skipped": skipped})
    db.commit()
    return {"imported": imported, "skipped": skipped,
            "errors": errors[:50], "total_errors": len(errors)}


@router.post("/import-geojson")
async def import_geojson(file: UploadFile = File(...),
                         user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    """GeoJSON FeatureCollection import; each feature needs resource_code,
    district_code, kind, surface_area_ha in properties and Polygon geometry."""
    if not _can_edit(user):
        raise HTTPException(403, "Insufficient role")
    try:
        doc = json.loads((await file.read()).decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        raise AppError("INVALID_JSON", "File is not valid JSON", 400)
    features = doc.get("features") if isinstance(doc, dict) else None
    if not isinstance(features, list):
        raise AppError("INVALID_GEOJSON", "Expected a FeatureCollection", 400)

    from ..models import Region as RegionModel
    districts = {r.code: r.id for r in db.scalars(select(RegionModel)).all()}
    errors, imported, skipped = [], 0, 0
    for i, feat in enumerate(features, start=1):
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        code = str(props.get("resource_code", "")).strip()
        if not code or geom.get("type") != "Polygon":
            errors.append({"row": i, "error": "missing resource_code or non-Polygon geometry"})
            skipped += 1
            continue
        if db.scalar(select(func.count(Resource.id)).where(Resource.resource_code == code)):
            errors.append({"row": i, "error": f"duplicate resource_code {code}"})
            skipped += 1
            continue
        district_id = districts.get(str(props.get("district_code", "")).strip())
        if not district_id:
            errors.append({"row": i, "error": "unknown district_code"})
            skipped += 1
            continue
        try:
            area = float(props["surface_area_ha"])
            assert 0 < area <= 10000
        except (KeyError, ValueError, AssertionError):
            errors.append({"row": i, "error": "invalid surface_area_ha"})
            skipped += 1
            continue
        ring = geom["coordinates"][0] if geom["coordinates"] else []
        lat = sum(p[1] for p in ring) / len(ring) if ring else None
        lon = sum(p[0] for p in ring) / len(ring) if ring else None
        if lat is None:
            errors.append({"row": i, "error": "empty polygon"})
            skipped += 1
            continue
        db.add(Resource(
            resource_code=code, kind=str(props.get("kind", "pond")).lower(),
            district_id=district_id, latitude=lat, longitude=lon,
            surface_area_ha=area, name=props.get("name"),
            boundary_geojson=geom, status=ResourceStatus.registered.value,
        ))
        imported += 1
    db.add(ImportRecord(kind="geojson", filename=file.filename or "upload.geojson",
                        total_rows=imported + skipped, imported_rows=imported,
                        skipped_rows=skipped, errors_json=errors[:100], imported_by=user.id))
    audit(db, actor=user, action="resources.import_geojson",
          detail={"imported": imported, "skipped": skipped})
    db.commit()
    return {"imported": imported, "skipped": skipped, "errors": errors[:50]}


@router.get("/coverage/report")
def frame_coverage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Frame coverage diagnostics: counts by district, kind and status."""
    rows = db.execute(
        select(Resource.district_id, Resource.kind, Resource.status,
               func.count(Resource.id), func.sum(Resource.surface_area_ha))
        .group_by(Resource.district_id, Resource.kind, Resource.status)
    ).all()
    total = db.scalar(select(func.count(Resource.id))) or 0
    with_geom = db.scalar(select(func.count(Resource.id)).where(
        Resource.boundary_geojson.is_not(None))) or 0
    grouped: dict = {}
    for district_id, kind, status, count, area in rows:
        g = grouped.setdefault(district_id, {"district_id": district_id,
                                             "by_kind": {}, "by_status": {},
                                             "count": 0, "area_ha": 0.0})
        g["count"] += int(count)
        g["area_ha"] += float(area or 0)
        g["by_kind"][kind] = g["by_kind"].get(kind, 0) + int(count)
        g["by_status"][status] = g["by_status"].get(status, 0) + int(count)
    return {"total_resources": int(total), "with_boundary": int(with_geom),
            "boundary_share_percent": round(100 * with_geom / total, 1) if total else 0,
            "by_district": list(grouped.values())}


# keep import of Region for typing at module bottom (avoids circular import noise)
from ..models import Region  # noqa: E402
