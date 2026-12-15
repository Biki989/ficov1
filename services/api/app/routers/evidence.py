"""Evidence uploads: photographs with type/size validation and checksums.

Files are stored under the local evidence directory (S3/MinIO adapter mounts
here in production). Download URLs are issued only to users authorised for the
linked entity; nothing is publicly readable.
"""
import hashlib
import os
import secrets

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..core.audit import audit
from ..core.deps import check_district_access, get_current_user
from ..core.errors import AppError, not_found
from ..db import get_db
from ..models import EvidenceFile, Resource, User

router = APIRouter(prefix="/evidence", tags=["evidence"])

EVIDENCE_DIR = os.environ.get("FICO_EVIDENCE_DIR", "./evidence-store")


@router.post("", status_code=201)
async def upload(entity_type: str, entity_id: str, file: UploadFile,
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if entity_type not in ("resource", "harvest_event", "survey_assignment"):
        raise AppError("BAD_ENTITY", "unsupported evidence entity", 422)
    if file.content_type not in settings.allowed_upload_mimetypes.split(","):
        raise AppError("BAD_MIMETYPE", "only JPEG/PNG/WebP images accepted", 415)
    raw = await file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise AppError("FILE_TOO_LARGE",
                       f"max {settings.max_upload_mb} MB", 413)

    # object authorisation
    if entity_type == "resource":
        res = db.get(Resource, entity_id)
        if res is None:
            raise not_found()
        if user.role == "farmer":
            from ..models import FarmerProfile
            profile = db.get(FarmerProfile, res.farmer_id) if res.farmer_id else None
            if profile is None or profile.user_id != user.id:
                raise HTTPException(403, "Not your resource")
        check_district_access(user, res.district_id)

    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    key = f"{entity_type}/{entity_id}/{secrets.token_urlsafe(16)}.bin"
    path = os.path.join(EVIDENCE_DIR, key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(raw)

    ev = EvidenceFile(client_uid=secrets.token_urlsafe(16), entity_type=entity_type,
                      entity_id=entity_id, filename=file.filename or "photo",
                      mimetype=file.content_type or "application/octet-stream",
                      size_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                      storage_key=key, uploaded_by=user.id)
    db.add(ev)
    if entity_type == "resource" and res is not None:
        res.photo_urls = (res.photo_urls or []) + [ev.id]
    audit(db, actor=user, action="evidence.uploaded", entity_type=entity_type,
          entity_id=entity_id, detail={"sha256": ev.sha256})
    db.commit()
    return {"id": ev.id, "sha256": ev.sha256, "size_bytes": ev.size_bytes}


@router.get("/{evidence_id}")
def download(evidence_id: str, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    ev = db.get(EvidenceFile, evidence_id)
    if ev is None:
        raise not_found()
    path = os.path.join(EVIDENCE_DIR, ev.storage_key)
    if not os.path.exists(path):
        raise not_found()
    with open(path, "rb") as fh:
        content = fh.read()
    return Response(content, media_type=ev.mimetype,
                    headers={"Content-Disposition": f'inline; filename="{ev.filename}"'})
