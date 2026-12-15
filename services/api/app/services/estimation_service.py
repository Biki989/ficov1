"""Estimation service: from database records to defensible statistical results.

Produces an immutable EstimationRun with persisted assumptions, warnings and
outputs, plus StatisticalResult rows for the state total, district domains and
species domains. The same function is used by the synchronous API path and the
background worker, so numbers cannot diverge between paths.

Distinguishing zero from unavailable: a sampled resource whose visit was
approved but recorded no harvest events contributes a genuine zero; a sampled
resource with no approved visit (or a recorded nonresponse) contributes a
missing value (None) and is handled by the documented respondent-based
reweighting adjustment.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import __version__
from ..engines.statistics import (EstimationError, StratumInput, domain_totals,
                                  linearized_ratio, stratified_srswor_total)
from ..models import (DesignStratum, EstimationRun, HarvestEvent, HarvestLine,
                      Region, Resource, ResourceFrame, RunStatus, SampleSelection,
                      SamplingDesign, Species, StatisticalResult,
                      SurveyAssignment, SurveyCycle)

PERIOD_FALLBACK = ("2025-04-01", "2026-03-31")


@dataclass
class _Unit:
    resource_id: str
    stratum: str
    district: str
    area_ha: float | None
    value: float | None          # production kg over the period (None = nonresponse)
    species_kg: dict             # species_code -> kg


def _period_for(db: Session, design: SamplingDesign) -> tuple[str, str]:
    cycle = db.get(SurveyCycle, design.cycle_id)
    if cycle and cycle.period_start and cycle.period_end:
        return cycle.period_start, cycle.period_end
    return PERIOD_FALLBACK


def _collect_units(db: Session, design: SamplingDesign) -> list[_Unit]:
    selections = db.scalars(select(SampleSelection).where(
        SampleSelection.design_id == design.id,
        SampleSelection.status == "in_frame")).all()
    if not selections:
        raise EstimationError("design has no drawn sample")
    resource_ids = [s.resource_id for s in selections]
    resources = {r.id: r for r in db.scalars(select(Resource).where(
        Resource.id.in_(resource_ids))).all()}
    assignment_state = dict(db.execute(
        select(SurveyAssignment.resource_id, SurveyAssignment.status)
        .where(SurveyAssignment.design_id == design.id)).all())

    period = _period_for(db, design)
    event_rows = db.execute(
        select(HarvestEvent.id, HarvestEvent.resource_id)
        .where(HarvestEvent.resource_id.in_(resource_ids),
               HarvestEvent.harvest_date >= period[0],
               HarvestEvent.harvest_date <= period[1],
               HarvestEvent.status.in_(["submitted", "approved"]))).all()
    event_ids = [eid for eid, _rid in event_rows]
    total_by_resource: dict[str, float] = {}
    species_by_resource: dict[str, dict[str, float]] = {}
    if event_ids:
        rows = db.execute(
            select(HarvestLine.event_id, HarvestLine.species_id, HarvestLine.weight_kg)
            .where(HarvestLine.event_id.in_(event_ids))).all()
        line_to_resource = {eid: rid for eid, rid in event_rows}
        species_map = {s.id: s.code for s in db.scalars(select(Species))}
        for _eid, sp_id, kg in rows:
            rid = line_to_resource[_eid]
            total_by_resource[rid] = total_by_resource.get(rid, 0.0) + float(kg)
            code = species_map.get(sp_id, sp_id)
            species_by_resource.setdefault(rid, {})
            species_by_resource[rid][code] = species_by_resource[rid].get(code, 0.0) + float(kg)

    units: list[_Unit] = []
    for sel in selections:
        res = resources.get(sel.resource_id)
        state = assignment_state.get(sel.resource_id)
        responded = state in ("submitted", "approved")
        if responded and sel.resource_id in total_by_resource:
            value: float | None = total_by_resource[sel.resource_id]
        elif responded:
            value = 0.0  # approved visit with no harvest records: genuine zero
        else:
            value = None  # nonresponse: unavailable, not zero
        units.append(_Unit(
            resource_id=sel.resource_id,
            stratum=sel.stratum_label,
            district=res.district_id if res else "unknown",
            area_ha=res.surface_area_ha if res else None,
            value=value,
            species_kg=species_by_resource.get(sel.resource_id, {}),
        ))
    return units


def run_estimation(db: Session, design_id: str, domain: str = "state",
                   actor_id: str | None = None) -> EstimationRun:
    """Execute the full estimation pipeline for an approved design."""
    design = db.get(SamplingDesign, design_id)
    if design is None:
        raise EstimationError("design not found")
    if design.status != "approved":
        raise EstimationError("design must be approved before estimation")
    strata_defs = db.scalars(select(DesignStratum).where(
        DesignStratum.design_id == design_id)).all()
    units = _collect_units(db, design)

    period = _period_for(db, design)
    frame = db.get(ResourceFrame, design.frame_id)
    district_names = {r.id: r.name for r in db.scalars(
        select(Region).where(Region.level == "district"))}

    def strata_inputs(value_key: str = "value", zero_sub_district: str | None = None,
                      species_code: str | None = None):
        inputs = []
        for sd in strata_defs:
            vals: list[float | None] = []
            aux: list[float | None] = []
            for u in units:
                if u.stratum != sd.label:
                    continue
                if zero_sub_district is not None:
                    in_domain = u.district == zero_sub_district
                    vals.append(u.value if (in_domain and u.value is not None) else 0.0)
                elif species_code is not None:
                    vals.append(u.species_kg.get(species_code, 0.0)
                                if u.value is not None else None)
                else:
                    vals.append(u.value)
                aux.append(u.area_ha)
            if vals:
                inputs.append(StratumInput(label=sd.label, population_n=sd.population_n,
                                           values=vals,
                                           auxiliary_totals=aux if aux and any(a is not None for a in aux) else None))
        return inputs

    run = EstimationRun(
        design_id=design_id, cycle_id=design.cycle_id, domain=domain,
        status=RunStatus.running.value, estimator_id="stratified_srswor_respondent_reweight_v1",
        estimator_config_json={
            "confidence_level": design.confidence_level,
            "allocation_method": design.allocation_method,
            "nonresponse_adjustment": "respondent_reweight_v1",
            "singleton_floor": True,
        },
        frame_version=frame.version_no if frame else None,
        design_version=design.version_no,
        code_version=__version__,
        random_seed=design.random_seed,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()

    dataset_hash = hashlib.sha256(json.dumps(
        {"design": design.design_hash, "period": list(period),
         "units": sorted((u.resource_id, u.value) for u in units)},
        sort_keys=True, default=str).encode()).hexdigest()
    run.dataset_hash = dataset_hash

    warnings: list[str] = []
    assumptions: list[str] = []
    try:
        base_inputs = strata_inputs()
        result = stratified_srswor_total(
            base_inputs, confidence_level=design.confidence_level,
            adjust_nonresponse=True, singleton_floor=True)
        assumptions.extend(result.pop("assumptions"))
        warnings.extend(result.pop("warnings"))

        # Respondency diagnostics per stratum.
        resp_rates = []
        for sd in strata_defs:
            vals = [u.value for u in units if u.stratum == sd.label]
            if vals:
                n_resp = sum(1 for v in vals if v is not None)
                resp_rates.append({"stratum": sd.label, "sampled": len(vals),
                                   "responded": n_resp,
                                   "respondency_rate": round(n_resp / len(vals), 3)})
        result["respondency_by_stratum"] = resp_rates

        # Productivity per hectare via linearized combined ratio estimator.
        productivity = None
        try:
            ratio = linearized_ratio(base_inputs, confidence_level=design.confidence_level)
            productivity = {"kg_per_ha": ratio["ratio"], "se": ratio["standard_error"],
                            "ci": list(ratio["ci"]), "estimator_id": ratio["estimator_id"]}
            assumptions.append(
                "Productivity per hectare uses a linearized combined ratio estimator "
                "with pond surface area (ha) as the auxiliary variable.")
        except EstimationError as exc:
            warnings.append(f"PRODUCTIVITY_UNAVAILABLE:{exc}")

        # District domains: zero-substitution within each district.
        district_results = {}
        for district in sorted({u.district for u in units}):
            d_inputs = strata_inputs(zero_sub_district=district)
            if not d_inputs:
                continue
            est = stratified_srswor_total(d_inputs,
                                          confidence_level=design.confidence_level,
                                          adjust_nonresponse=False, singleton_floor=True)
            est.pop("assumptions", None)
            dom_warnings = est.pop("warnings", [])
            dom_warnings.append(
                "DOMAIN_ZERO_SUBSTITUTION: units outside the district and "
                "nonrespondents contribute zeros; interpret alongside overall "
                "nonresponse.")
            district_results[district_names.get(district, district)] = {
                "estimate_kg": est["estimate_kg"],
                "standard_error_kg": est["standard_error_kg"],
                "ci_lower_kg": est["ci_lower_kg"], "ci_upper_kg": est["ci_upper_kg"],
                "rse_percent": est["rse_percent"],
                "warnings": dom_warnings}

        # Species domains.
        species_results = {}
        for sp in sorted({code for u in units for code in u.species_kg}):
            sp_inputs = strata_inputs(species_code=sp)
            if not sp_inputs:
                continue
            est = stratified_srswor_total(sp_inputs,
                                          confidence_level=design.confidence_level,
                                          adjust_nonresponse=False, singleton_floor=True)
            est.pop("assumptions", None)
            est.pop("warnings", None)
            species_results[sp] = {
                "estimate_kg": est["estimate_kg"],
                "standard_error_kg": est["standard_error_kg"],
                "ci_lower_kg": est["ci_lower_kg"], "ci_upper_kg": est["ci_upper_kg"],
                "rse_percent": est["rse_percent"]}

        run.status = RunStatus.completed.value
        run.assumptions_json = assumptions
        run.warnings_json = warnings
        run.finished_at = datetime.now(timezone.utc)
        run.result_json = {
            "state_total": result,
            "productivity": productivity,
            "district_domains": district_results,
            "species_domains": species_results,
            "period": list(period),
            "respondent_n": result["respondent_n"],
            "sampled_n": result["sampled_n"],
        }

        period_label = f"{period[0][:4]}–{period[1][:4]}"
        db.add(StatisticalResult(
            run_id=run.id, domain_label="Assam (estimated)", period=period_label,
            estimate_kg=result["estimate_kg"], variance=result["variance_kg2"],
            standard_error_kg=result["standard_error_kg"],
            ci_lower_kg=result["ci_lower_kg"], ci_upper_kg=result["ci_upper_kg"],
            confidence_level=design.confidence_level, rse_percent=result["rse_percent"],
            sample_n=result["respondent_n"], population_n=result["population_n"],
            productivity_kg_per_ha=productivity["kg_per_ha"] if productivity else None,
            quality_flags=warnings))
        for dname, dres in district_results.items():
            db.add(StatisticalResult(
                run_id=run.id, domain_label=f"district:{dname}", period=period_label,
                estimate_kg=dres["estimate_kg"],
                standard_error_kg=dres["standard_error_kg"],
                ci_lower_kg=dres["ci_lower_kg"], ci_upper_kg=dres["ci_upper_kg"],
                confidence_level=design.confidence_level, rse_percent=dres["rse_percent"],
                quality_flags=dres["warnings"]))
        for sp, sres in species_results.items():
            db.add(StatisticalResult(
                run_id=run.id, domain_label=f"species:{sp}", period=period_label,
                estimate_kg=sres["estimate_kg"],
                standard_error_kg=sres["standard_error_kg"],
                ci_lower_kg=sres["ci_lower_kg"], ci_upper_kg=sres["ci_upper_kg"],
                confidence_level=design.confidence_level, rse_percent=sres["rse_percent"]))
    except EstimationError as exc:
        run.status = RunStatus.failed.value
        run.error = str(exc)
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise
    db.commit()
    return run
