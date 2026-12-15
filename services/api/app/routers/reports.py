"""Reports and publications endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import get_current_user, require_roles
from ..core.errors import not_found
from ..db import get_db
from ..models import Publication, Report, User
from ..services.report_service import (PublicationError, REPORT_KINDS,
                                       generate_report, transition_publication)

router = APIRouter(prefix="/reports", tags=["reports"])

REPORT_ROLES = ("super_admin", "state_admin", "district_officer", "statistician")


class GenerateIn(BaseModel):
    kind: str
    params: dict = Field(default_factory=dict)


@router.get("/kinds")
def kinds(user: User = Depends(get_current_user)):
    return [{"kind": k, "title": v} for k, v in REPORT_KINDS.items()]


@router.get("")
def list_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Report).order_by(Report.created_at.desc()).limit(50)).all()
    return [{"id": r.id, "kind": r.kind, "title": r.title, "status": r.status,
             "params": r.params_json, "created_at": r.created_at.isoformat()}
            for r in rows]


@router.post("/generate", status_code=201)
def generate(payload: GenerateIn, user: User = Depends(require_roles(*REPORT_ROLES)),
             db: Session = Depends(get_db)):
    try:
        report, files = generate_report(db, payload.kind, payload.params, user.id)
    except ValueError as exc:
        raise HTTPException(422, {"code": "REPORT_FAILED", "message": str(exc)})
    audit(db, actor=user, action="report.generated", entity_type="report",
          entity_id=report.id, detail={"kind": payload.kind})
    db.commit()
    return {"id": report.id, "kind": report.kind, "formats": list(files.keys())}


@router.get("/{report_id}/download/{fmt}")
def download(report_id: str, fmt: str, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if report is None:
        raise not_found()
    try:
        _row, files = generate_report(db, report.kind, report.params_json, user.id)
    except ValueError as exc:
        raise HTTPException(422, {"code": "REPORT_FAILED", "message": str(exc)})
    if fmt not in files:
        raise HTTPException(404, f"format {fmt} unavailable for this report")
    media = {"pdf": "application/pdf", "xlsx":
             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
             "csv": "text/csv", "json": "application/json",
             "geojson": "application/geo+json"}[fmt]
    filename = f"{report.kind}-{report.id[:8]}.{fmt}"
    return Response(files[fmt], media_type=media,
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


# --------------------------------------------------------- publications

class PublicationIn(BaseModel):
    title: str = Field(max_length=200)
    description: str | None = None
    run_id: str | None = None
    report_id: str | None = None


@router.get("/publications")
def list_publications(user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    rows = db.scalars(select(Publication).order_by(
        Publication.created_at.desc())).all()
    return [{"id": p.id, "title": p.title, "description": p.description,
             "status": p.status, "run_id": p.run_id, "report_id": p.report_id,
             "is_public": p.is_public, "created_by": p.created_by,
             "approved_by": p.approved_by} for p in rows]


@router.post("/publications", status_code=201)
def create_publication(payload: PublicationIn,
                       user: User = Depends(require_roles(*REPORT_ROLES)),
                       db: Session = Depends(get_db)):
    pub = Publication(**payload.model_dump(), status="draft", created_by=user.id)
    db.add(pub)
    db.commit()
    return {"id": pub.id, "status": pub.status}


class PublicationActionIn(BaseModel):
    action: str = Field(pattern="^(submit_review|approve|publish|withdraw)$")
    note: str | None = None


@router.post("/publications/{pub_id}/action")
def publication_action(pub_id: str, payload: PublicationActionIn,
                       user: User = Depends(require_roles(*REPORT_ROLES)),
                       db: Session = Depends(get_db)):
    pub = db.get(Publication, pub_id)
    if pub is None:
        raise not_found()
    try:
        transition_publication(db, pub, payload.action, user.id, user.role)
    except PublicationError as exc:
        raise HTTPException(409, {"code": "WORKFLOW", "message": str(exc)})
    audit(db, actor=user, action="publication.action", entity_type="publication",
          entity_id=pub_id, detail={"action": payload.action, "status": pub.status})
    db.commit()
    return {"id": pub.id, "status": pub.status}
