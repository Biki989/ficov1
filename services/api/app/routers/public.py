"""Public (unauthenticated) endpoints: approved aggregate statistics and
publications only. Small-cell and sensitive values are suppressed. Private
farmer information, pond coordinates and raw records are never exposed here.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import EstimationRun, Publication, StatisticalResult

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/statistics")
def public_statistics(db: Session = Depends(get_db)):
    """Aggregate statistics from the latest completed estimation run."""
    run = db.scalar(select(EstimationRun).where(
        EstimationRun.status == "completed").order_by(
        EstimationRun.finished_at.desc()).limit(1))
    if run is None:
        return {"has_estimate": False,
                "message": "No approved estimate has been published yet."}
    results = db.scalars(select(StatisticalResult).where(
        StatisticalResult.run_id == run.id)).all()
    state = next((r for r in results if r.domain_label.startswith("Assam")), None)
    if state is None:
        return {"has_estimate": False}

    def rounded(x):
        return round(x, 1) if x is not None else None

    MIN_DOMAIN_ESTIMATE_KG = 1000  # small-cell suppression threshold
    districts = []
    for r in results:
        if r.domain_label.startswith("district:"):
            if r.estimate_kg < MIN_DOMAIN_ESTIMATE_KG:
                continue  # suppress small cells
            districts.append({
                "domain": r.domain_label.replace("district:", ""),
                "estimate_tonnes": rounded(r.estimate_kg / 1000),
                "ci_lower_tonnes": rounded((r.ci_lower_kg or 0) / 1000),
                "ci_upper_tonnes": rounded((r.ci_upper_kg or 0) / 1000),
            })
    species = []
    for r in results:
        if r.domain_label.startswith("species:"):
            if r.estimate_kg < MIN_DOMAIN_ESTIMATE_KG:
                continue
            species.append({"code": r.domain_label.replace("species:", ""),
                            "estimate_tonnes": rounded(r.estimate_kg / 1000)})

    disclosure_note = (
        "Aggregate statistics computed from a probability sample. Small-cell "
        "values below 1,000 kg are suppressed to protect confidentiality. "
        "Figures are demonstration outputs of the FICO statistical engine on "
        "synthetic demonstration data and are not official statistics.")
    return {
        "has_estimate": True,
        "period": state.period,
        "state": {"estimate_tonnes": rounded(state.estimate_kg / 1000),
                  "ci_lower_tonnes": rounded((state.ci_lower_kg or 0) / 1000),
                  "ci_upper_tonnes": rounded((state.ci_upper_kg or 0) / 1000),
                  "rse_percent": rounded(state.rse_percent),
                  "productivity_kg_per_ha": rounded(state.productivity_kg_per_ha)
                  if state.productivity_kg_per_ha else None,
                  "sample_n": state.sample_n},
        "districts": districts,
        "species": species,
        "disclosure_note": disclosure_note,
        "run_reference": run.id,
    }


@router.get("/publications")
def public_publications(db: Session = Depends(get_db)):
    rows = db.scalars(select(Publication).where(
        Publication.is_public == True,  # noqa: E712
        Publication.status == "published")).all()
    return [{"id": p.id, "title": p.title, "description": p.description,
             "run_id": p.run_id, "published_at": p.published_at.isoformat()
             if p.published_at else None} for p in rows]
