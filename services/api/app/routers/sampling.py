"""Sampling Studio: multi-step design wizard backed by reproducible selection.

Wizard steps map to API calls:
  1–3  frame chosen (frozen) and eligible resources resolved
  4    strata auto-derived from frame composition (district x intensity)
  5–6  allocation resolved (total_n or precision target; proportional/neyman)
  7    POST .../select — deterministic draw (persisted seed + algorithm version)
  8    inclusion probabilities and weights returned by .../selections
  9    rotation groups configured on design creation
  10   POST .../approve — design frozen; approved designs are immutable.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import get_current_user, require_roles
from ..core.errors import AppError, not_found
from ..db import get_db
from ..engines import sampling as sampler
from ..models import (FrameMembership, Resource, ResourceFrame, SampleSelection,
                      SamplingDesign, DesignStratum, SurveyAssignment, SurveyCycle, User)

router = APIRouter(prefix="/sampling", tags=["sampling"])

DESIGN_ROLES = ("super_admin", "state_admin", "statistician")
APPROVER_ROLES = ("super_admin", "state_admin")


class DesignIn(BaseModel):
    cycle_id: str
    frame_id: str
    name: str | None = Field(default=None, max_length=160)
    allocation_method: str = Field(default="proportional", pattern="^(proportional|neyman)$")
    total_n: int | None = Field(default=None, ge=1)
    target_rse_percent: float | None = Field(default=None, gt=0, le=100)
    variance_hints: dict[str, float | None] | None = None
    min_per_stratum: int = Field(default=2, ge=1)
    nonresponse_allowance_pct: float = Field(default=0, ge=0, le=60)
    confidence_level: float = Field(default=0.95, gt=0.5, lt=1)
    random_seed: int | None = None
    rotation_group_count: int | None = Field(default=None, ge=1, le=20)
    rotation_method: str | None = Field(default=None, max_length=30)
    stratify_by: list[str] = Field(default_factory=lambda: ["district_id", "intensity"])
    estimator: str = Field(default="stratified_srswor")


def _frame_members(db: Session, frame_id: str) -> dict[str, list[tuple[str, Resource]]]:
    rows = db.execute(
        select(FrameMembership, Resource)
        .join(Resource, Resource.id == FrameMembership.resource_id)
        .where(FrameMembership.frame_id == frame_id)).all()
    return {m.id: (m.resource_id, r) for m, r in rows}


def _derive_strata(members: dict[str, tuple[str, Resource]],
                   stratify_by: list[str]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for membership_id, (rid, res) in members.items():
        parts = []
        for field in stratify_by:
            val = getattr(res, field, None)
            if field == "district_id":
                parts.append(str(val or "unknown"))
            else:
                parts.append(str(val or "unspecified"))
        label = " | ".join(parts)
        groups.setdefault(label, []).append(rid)
    return groups


@router.get("/designs")
def list_designs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    designs = db.scalars(select(SamplingDesign).order_by(
        SamplingDesign.created_at.desc())).all()
    out = []
    for d in designs:
        cycle = db.get(SurveyCycle, d.cycle_id)
        n_sel = db.scalar(select(func.count(SampleSelection.id)).where(
            SampleSelection.design_id == d.id)) or 0
        out.append({
            "id": d.id, "version_no": d.version_no, "status": d.status,
            "cycle_id": d.cycle_id, "cycle_name": cycle.name if cycle else None,
            "frame_id": d.frame_id, "allocation_method": d.allocation_method,
            "random_seed": d.random_seed, "approved_at": d.approved_at.isoformat() if d.approved_at else None,
            "selections": int(n_sel), "confidence_level": d.confidence_level,
            "nonresponse_allowance_pct": d.nonresponse_allowance_pct,
            "created_at": d.created_at.isoformat(),
        })
    return out


@router.get("/designs/{design_id}")
def get_design(design_id: str, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    design = db.get(SamplingDesign, design_id)
    if design is None:
        raise not_found()
    strata = db.scalars(select(DesignStratum).where(
        DesignStratum.design_id == design_id)).all()
    selections = db.scalars(select(SampleSelection).where(
        SampleSelection.design_id == design_id)).all()
    return {
        "id": design.id, "version_no": design.version_no, "status": design.status,
        "cycle_id": design.cycle_id, "frame_id": design.frame_id,
        "allocation_method": design.allocation_method,
        "estimator": design.estimator, "random_seed": design.random_seed,
        "confidence_level": design.confidence_level,
        "nonresponse_allowance_pct": design.nonresponse_allowance_pct,
        "min_per_stratum": design.min_per_stratum,
        "rotation_group_count": design.rotation_group_count,
        "rotation_method": design.rotation_method,
        "selection_algorithm": design.selection_algorithm,
        "design_hash": design.design_hash,
        "approved_at": design.approved_at.isoformat() if design.approved_at else None,
        "strata": [{"id": s.id, "label": s.label, "population_n": s.population_n,
                    "sample_n": s.sample_n, "is_census": s.is_census,
                    "variance_hint": s.variance_hint} for s in strata],
        "selections": [{"resource_id": s.resource_id, "stratum_label": s.stratum_label,
                        "inclusion_probability": s.inclusion_probability,
                        "sampling_weight": s.sampling_weight,
                        "rotation_group": s.rotation_group, "status": s.status,
                        "reserve_rank": s.reserve_rank} for s in selections],
    }


@router.post("/designs", status_code=201)
def create_design(payload: DesignIn, user: User = Depends(require_roles(*DESIGN_ROLES)),
                  db: Session = Depends(get_db)):
    frame = db.get(ResourceFrame, payload.frame_id)
    if frame is None:
        raise not_found()
    if frame.status != "frozen":
        raise AppError("FRAME_NOT_FROZEN",
                       "Sampling requires a frozen (immutable) resource-frame version", 409)
    cycle = db.get(SurveyCycle, payload.cycle_id)
    if cycle is None:
        raise not_found()

    members = _frame_members(db, frame.id)
    groups = _derive_strata(members, payload.stratify_by)
    variance_hints = payload.variance_hints or {}
    alloc = sampler.resolve_allocation(
        strata_members=groups,
        total_n=payload.total_n,
        method=payload.allocation_method,
        target_rse_percent=payload.target_rse_percent,
        variance_hints=variance_hints,
        min_per_stratum=payload.min_per_stratum,
        nonresponse_allowance_pct=payload.nonresponse_allowance_pct,
    )

    seed = payload.random_seed if payload.random_seed is not None else 20260000 + (
        db.scalar(select(func.count(SamplingDesign.id))) or 0)
    design = SamplingDesign(
        cycle_id=payload.cycle_id, frame_id=payload.frame_id,
        estimator=payload.estimator, allocation_method=payload.allocation_method,
        random_seed=seed, target_rse_percent=payload.target_rse_percent,
        nonresponse_allowance_pct=payload.nonresponse_allowance_pct,
        confidence_level=payload.confidence_level,
        min_per_stratum=payload.min_per_stratum,
        rotation_group_count=payload.rotation_group_count,
        rotation_method=payload.rotation_method,
        selection_algorithm=sampler.SELECTION_ALGORITHM,
    )
    db.add(design)
    db.flush()

    for label in sorted(groups):
        N_h = len(groups[label])
        n_h = alloc[label]
        db.add(DesignStratum(
            design_id=design.id, label=label, population_n=N_h, sample_n=n_h,
            variance_hint=variance_hints.get(label),
            is_census=(n_h == N_h),
            definition_json={"stratify_by": payload.stratify_by},
        ))

    payload_hash = sampler.design_hash({
        "frame_id": frame.id, "frame_hash": frame.frame_hash,
        "allocation": alloc, "seed": seed, "method": payload.allocation_method,
        "stratify_by": payload.stratify_by,
        "min_per_stratum": payload.min_per_stratum,
        "allowance": payload.nonresponse_allowance_pct,
        "confidence": payload.confidence_level,
    })
    design.design_hash = payload_hash
    audit(db, actor=user, action="sampling.design_created", entity_type="sampling_design",
          entity_id=design.id, detail={"allocation": alloc, "seed": seed})
    db.commit()
    return {"id": design.id, "allocation": alloc, "random_seed": seed,
            "design_hash": payload_hash,
            "strata": [{"label": l, "N_h": len(groups[l]), "n_h": alloc[l]}
                       for l in sorted(groups)]}


@router.post("/designs/{design_id}/select")
def select_sample(design_id: str, with_rotation: bool = False,
                  user: User = Depends(require_roles(*DESIGN_ROLES)),
                  db: Session = Depends(get_db)):
    design = db.get(SamplingDesign, design_id)
    if design is None:
        raise not_found()
    if design.status != "draft":
        raise AppError("DESIGN_IMMUTABLE", "Approved designs cannot be re-drawn", 409)
    existing = db.scalar(select(func.count(SampleSelection.id)).where(
        SampleSelection.design_id == design_id))
    if existing:
        raise AppError("SELECTION_EXISTS", "Sample already drawn for this design", 409)

    strata = db.scalars(select(DesignStratum).where(
        DesignStratum.design_id == design_id)).all()
    members = _frame_members(db, design.frame_id)
    # stratum labels in design may use derived composition; re-derive groups
    groups_by_label = {}
    strata_rows = db.execute(
        select(FrameMembership, Resource)
        .join(Resource, Resource.id == FrameMembership.resource_id)
        .where(FrameMembership.frame_id == design.frame_id)).all()
    def label_for(res: Resource) -> str:
        fields = db.scalar(select(DesignStratum.definition_json).where(
            DesignStratum.design_id == design_id).limit(1)) or {}
        parts = []
        for f in fields.get("stratify_by", ["district_id", "intensity"]):
            val = getattr(res, f, None)
            parts.append(str(val or ("unknown" if f == "district_id" else "unspecified")))
        return " | ".join(parts)

    for _m, r in strata_rows:
        groups_by_label.setdefault(label_for(r), []).append(r.id)

    n_h = {s.label: s.sample_n for s in strata}
    try:
        rows = sampler.select_sample(groups_by_label, n_h, design.random_seed,
                                     min_per_stratum=design.min_per_stratum)
    except sampler.SamplingError as exc:
        raise AppError("INVALID_DESIGN", str(exc), 422)

    if with_rotation and design.rotation_group_count:
        rows = sampler.assign_rotation_groups(rows, design.rotation_group_count,
                                              design.random_seed,
                                              design.rotation_method or "independent_resample_v1")
    for row in rows:
        db.add(SampleSelection(design_id=design.id, **{
            k: v for k, v in row.items() if k in (
                "resource_id", "stratum_label", "inclusion_probability",
                "sampling_weight", "rotation_group", "status")}))
    audit(db, actor=user, action="sampling.selected", entity_type="sampling_design",
          entity_id=design_id, detail={"n": len(rows), "seed": design.random_seed})
    db.commit()
    return {"selected": len(rows),
            "inclusion_probabilities": sorted({round(r["inclusion_probability"], 6)
                                               for r in rows})}


@router.post("/designs/{design_id}/approve")
def approve_design(design_id: str, user: User = Depends(require_roles(*APPROVER_ROLES)),
                   db: Session = Depends(get_db)):
    design = db.get(SamplingDesign, design_id)
    if design is None:
        raise not_found()
    if design.status != "draft":
        raise AppError("DESIGN_IMMUTABLE", "Design already approved or superseded", 409)
    n_sel = db.scalar(select(func.count(SampleSelection.id)).where(
        SampleSelection.design_id == design_id)) or 0
    if n_sel == 0:
        raise AppError("NO_SELECTION", "Draw the sample before approval", 422)
    design.status = "approved"
    design.approved_by = user.id
    design.approved_at = datetime.now(timezone.utc)

    # Materialise survey assignments for the approved sample (unsurveyed state).
    cycle = db.get(SurveyCycle, design.cycle_id)
    selections = db.scalars(select(SampleSelection).where(
        SampleSelection.design_id == design_id,
        SampleSelection.status == "in_frame")).all()
    for s in selections:
        db.add(SurveyAssignment(
            client_uid=f"assign-{design.id}-{s.resource_id}",
            cycle_id=design.cycle_id, design_id=design.id,
            resource_id=s.resource_id, status="assigned",
            scheduled_for=cycle.period_start if cycle else None))
    audit(db, actor=user, action="sampling.approved", entity_type="sampling_design",
          entity_id=design_id, detail={"assignments": len(selections)})
    db.commit()
    return {"ok": True, "assignments_created": len(selections)}


@router.post("/designs/{design_id}/amend", status_code=201)
def amend_design(design_id: str, user: User = Depends(require_roles(*DESIGN_ROLES)),
                 db: Session = Depends(get_db)):
    """Create a new draft version superseding the approved design (audit-recorded)."""
    old = db.get(SamplingDesign, design_id)
    if old is None:
        raise not_found()
    if old.status == "draft":
        raise AppError("STILL_DRAFT", "Amendment applies to an approved design", 409)
    vno = (db.scalar(select(func.max(SamplingDesign.version_no)).where(
        SamplingDesign.cycle_id == old.cycle_id)) or 0) + 1
    new = SamplingDesign(
        version_no=vno, supersedes_id=old.id, cycle_id=old.cycle_id, frame_id=old.frame_id,
        estimator=old.estimator, allocation_method=old.allocation_method,
        random_seed=old.random_seed, target_rse_percent=old.target_rse_percent,
        nonresponse_allowance_pct=old.nonresponse_allowance_pct,
        confidence_level=old.confidence_level, min_per_stratum=old.min_per_stratum,
        rotation_group_count=old.rotation_group_count,
        rotation_method=old.rotation_method,
        selection_algorithm=old.selection_algorithm)
    db.add(new)
    db.flush()
    for s in db.scalars(select(DesignStratum).where(DesignStratum.design_id == old.id)):
        db.add(DesignStratum(design_id=new.id, label=s.label,
                             definition_json=s.definition_json,
                             population_n=s.population_n, sample_n=s.sample_n,
                             variance_hint=s.variance_hint, is_census=s.is_census))
    old.status = "superseded"
    audit(db, actor=user, action="sampling.amended", entity_type="sampling_design",
          entity_id=new.id, detail={"supersedes": old.id})
    db.commit()
    return {"id": new.id, "version_no": vno}


@router.get("/designs/{design_id}/export")
def export_design(design_id: str, format: str = "csv",
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    design = db.get(SamplingDesign, design_id)
    if design is None:
        raise not_found()
    rows = db.execute(
        select(SampleSelection, Resource)
        .join(Resource, Resource.id == SampleSelection.resource_id)
        .where(SampleSelection.design_id == design_id)).all()
    if format == "json":
        import json as _json
        return {"design_id": design_id, "seed": design.random_seed,
                "algorithm": design.selection_algorithm,
                "rows": [{"resource_id": s.resource_id, "stratum": s.stratum_label,
                          "pi": s.inclusion_probability, "weight": s.sampling_weight,
                          "code": r.resource_code} for s, r in rows]}
    lines = ["resource_id,resource_code,stratum,inclusion_probability,sampling_weight,rotation_group,status"]
    for s, r in rows:
        lines.append(f"{s.resource_id},{r.resource_code},\"{s.stratum_label}\","
                     f"{s.inclusion_probability:.6f},{s.sampling_weight:.6f},"
                     f"{s.rotation_group or ''},{s.status}")
    return Response("\n".join(lines), media_type="text/csv",
                    headers={"Content-Disposition":
                             f"attachment; filename=design-{design_id[:8]}-sample.csv"})
