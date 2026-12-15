"""Estimation API: run estimators over approved designs, read results.

Every result carries a "How was this calculated?" payload (§8.9): estimator
identifier, configuration, assumptions, warnings, dataset hash, frame/design
versions, code version and calculation timestamps.
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from ..core.audit import audit
from ..core.deps import get_current_user, require_roles
from ..core.errors import not_found
from ..db import get_db
from ..engines.statistics import EstimationError
from ..models import (EstimationRun, Report, RunStatus, SampleSelection,
                      StatisticalResult, SurveyAssignment, User)
from ..services.estimation_service import run_estimation

router = APIRouter(prefix="/estimation", tags=["estimation"])

RUN_ROLES = ("super_admin", "state_admin", "statistician")


class RunIn(BaseModel):
    design_id: str
    domain: str = Field(default="state", pattern="^(state|district:[A-Za-z0-9_-]+)$")


@router.post("/runs")
def create_run(payload: RunIn, user: User = Depends(require_roles(*RUN_ROLES)),
               db: Session = Depends(get_db)):
    """Small designs run synchronously; larger ones are queued for the worker
    and return 202 with the run id (poll GET /runs/{id})."""
    n_sampled = db.scalar(select(func.count(SampleSelection.id)).where(
        SampleSelection.design_id == payload.design_id)) or 0
    try:
        if n_sampled <= 400:
            run = run_estimation(db, payload.design_id, payload.domain, actor_id=user.id)
            status_code = 201
        else:
            from ..models import BackgroundJob
            job = BackgroundJob(kind="estimation", payload_json={
                "design_id": payload.design_id, "domain": payload.domain})
            db.add(job)
            run = EstimationRun(design_id=payload.design_id, cycle_id="pending",
                                domain=payload.domain,
                                status=RunStatus.pending.value,
                                estimator_id="stratified_srswor_respondent_reweight_v1")
            db.add(run)
            db.flush()
            job.payload_json["run_id"] = run.id
            status_code = 202
    except EstimationError as exc:
        raise HTTPException(422, {"code": "ESTIMATION_FAILED", "message": str(exc)})
    audit(db, actor=user, action="estimation.run_created", entity_type="estimation_run",
          entity_id=run.id, detail={"domain": payload.domain})
    db.commit()
    return JSONResponse(status_code=status_code,
                        content={"run_id": run.id, "status": run.status})


@router.get("/runs")
def list_runs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    runs = db.scalars(select(EstimationRun).order_by(
        EstimationRun.created_at.desc()).limit(50)).all()
    return [{"id": r.id, "design_id": r.design_id, "cycle_id": r.cycle_id,
             "domain": r.domain, "status": r.status,
             "estimator_id": r.estimator_id,
             "created_at": r.created_at.isoformat(),
             "finished_at": r.finished_at.isoformat() if r.finished_at else None,
             "error": r.error} for r in runs]


@router.get("/runs/{run_id}")
def get_run(run_id: str, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    run = db.get(EstimationRun, run_id)
    if run is None:
        raise not_found()
    return {
        "id": run.id, "design_id": run.design_id, "cycle_id": run.cycle_id,
        "domain": run.domain, "status": run.status, "estimator_id": run.estimator_id,
        "estimator_config": run.estimator_config_json,
        "dataset_hash": run.dataset_hash, "frame_version": run.frame_version,
        "design_version": run.design_version, "code_version": run.code_version,
        "random_seed": run.random_seed, "assumptions": run.assumptions_json,
        "warnings": run.warnings_json, "result": run.result_json,
        "error": run.error,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "created_at": run.created_at.isoformat(),
    }


@router.get("/runs/{run_id}/results")
def run_results(run_id: str, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    rows = db.scalars(select(StatisticalResult).where(
        StatisticalResult.run_id == run_id)).all()
    return [{"id": s.id, "domain_label": s.domain_label, "period": s.period,
             "estimate_kg": s.estimate_kg, "standard_error_kg": s.standard_error_kg,
             "ci_lower_kg": s.ci_lower_kg, "ci_upper_kg": s.ci_upper_kg,
             "rse_percent": s.rse_percent, "sample_n": s.sample_n,
             "population_n": s.population_n,
             "productivity_kg_per_ha": s.productivity_kg_per_ha,
             "quality_flags": s.quality_flags} for s in rows]


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Latest completed state run + district/species breakdown for dashboards."""
    run = db.scalar(select(EstimationRun).where(
        EstimationRun.status == "completed").order_by(
        EstimationRun.finished_at.desc()).limit(1))
    if run is None:
        return {"has_estimate": False,
                "message": "No completed estimation run yet. Approve a sampling design "
                           "and execute an estimation run."}
    results = db.scalars(select(StatisticalResult).where(
        StatisticalResult.run_id == run.id)).all()
    state = next((r for r in results if r.domain_label.startswith("Assam")), None)
    districts = [r for r in results if r.domain_label.startswith("district:")]
    species = [r for r in results if r.domain_label.startswith("species:")]

    # Survey completion metrics.
    total_assignments = db.scalar(select(func.count(SurveyAssignment.id))) or 0
    approved = db.scalar(select(func.count(SurveyAssignment.id)).where(
        SurveyAssignment.status == "approved")) or 0
    pending_verification = db.scalar(select(func.count(SurveyAssignment.id)).where(
        SurveyAssignment.status == "submitted")) or 0
    from ..models import Resource, VerificationTask
    registered = db.scalar(select(func.count(Resource.id))) or 0
    open_tasks = db.scalar(select(func.count(VerificationTask.id)).where(
        VerificationTask.status == "open")) or 0

    return {
        "has_estimate": True,
        "run": {"id": run.id, "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                "estimator_id": run.estimator_id, "code_version": run.code_version,
                "warnings": run.warnings_json, "assumptions": run.assumptions_json,
                "dataset_hash": run.dataset_hash,
                "frame_version": run.frame_version, "design_version": run.design_version,
                "random_seed": run.random_seed},
        "state_total": {"estimate_kg": state.estimate_kg,
                        "standard_error_kg": state.standard_error_kg,
                        "ci_lower_kg": state.ci_lower_kg, "ci_upper_kg": state.ci_upper_kg,
                        "rse_percent": state.rse_percent,
                        "productivity_kg_per_ha": state.productivity_kg_per_ha,
                        "sample_n": state.sample_n,
                        "population_n": state.population_n,
                        "period": state.period} if state else None,
        "districts": [{"domain": r.domain_label.replace("district:", ""),
                       "estimate_kg": r.estimate_kg, "se_kg": r.standard_error_kg,
                       "ci_lower_kg": r.ci_lower_kg, "ci_upper_kg": r.ci_upper_kg,
                       "rse_percent": r.rse_percent} for r in districts],
        "species": [{"code": r.domain_label.replace("species:", ""),
                     "estimate_kg": r.estimate_kg, "se_kg": r.standard_error_kg,
                     "rse_percent": r.rse_percent} for r in species],
        "operations": {"registered_resources": int(registered),
                       "total_assignments": int(total_assignments),
                       "approved_visits": int(approved),
                       "pending_verification": int(pending_verification),
                       "open_verification_tasks": int(open_tasks)},
    }
