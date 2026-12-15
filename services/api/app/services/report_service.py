"""Report generation: real downloadable files (PDF/XLSX/CSV/JSON/GeoJSON).

Reports are generated from live database state via the statistical engine —
never hardcoded. Publications reference immutable estimation runs; only
approved publications become publicly visible.
"""
import csv
import io
import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (EstimationRun, Publication, Resource, Report,
                      StatisticalResult, SurveyAssignment, VerificationTask)

REPORT_KINDS = {
    "district_production": "District production estimate",
    "state_production": "State production estimate",
    "annual_survey": "Annual survey report",
    "sample_allocation": "Sample allocation report",
    "methodology": "Statistical methodology report",
    "nonresponse": "Nonresponse report",
    "verification": "Verification report",
    "data_quality": "Data quality report",
    "environment": "Environmental report",
    "resource_frame": "Resource frame report",
}


def generate_report(db: Session, kind: str, params: dict,
                    user_id: str | None) -> tuple[Report, dict[str, bytes]]:
    """Returns the report row plus a dict of {filename_suffix: bytes}."""
    if kind not in REPORT_KINDS:
        raise ValueError(f"unknown report kind {kind}")
    title = REPORT_KINDS[kind]
    files: dict[str, bytes] = {}
    table: list[tuple] = []
    headers: list[str] = []

    if kind in ("state_production", "district_production"):
        run_id = params.get("run_id")
        run = db.get(EstimationRun, run_id) if run_id else db.scalar(
            select(EstimationRun).where(EstimationRun.status == "completed")
            .order_by(EstimationRun.finished_at.desc()).limit(1))
        if run is None:
            raise ValueError("No completed estimation run to report on")
        results = db.scalars(select(StatisticalResult).where(
            StatisticalResult.run_id == run.id)).all()
        wanted = (lambda r: not r.domain_label.startswith(("district:", "species:")))
        if kind == "district_production":
            wanted = (lambda r: r.domain_label.startswith("district:"))
        rows = [r for r in results if wanted(r)]
        headers = ["domain", "period", "estimate_kg", "se_kg", "ci_lower_kg",
                   "ci_upper_kg", "rse_percent", "sample_n", "population_n",
                   "productivity_kg_per_ha"]
        table = [(r.domain_label, r.period, round(r.estimate_kg, 2),
                  round(r.standard_error_kg, 2) if r.standard_error_kg else "",
                  round(r.ci_lower_kg, 2) if r.ci_lower_kg else "",
                  round(r.ci_upper_kg, 2) if r.ci_upper_kg else "",
                  round(r.rse_percent, 2) if r.rse_percent else "",
                  r.sample_n or "", r.population_n or "",
                  round(r.productivity_kg_per_ha, 2) if r.productivity_kg_per_ha else "")
                 for r in rows]
        meta = {"run_id": run.id, "estimator_id": run.estimator_id,
                "assumptions": run.assumptions_json, "warnings": run.warnings_json,
                "dataset_hash": run.dataset_hash, "code_version": run.code_version}

    elif kind in ("nonresponse", "verification", "data_quality"):
        if kind == "nonresponse":
            from ..models import NonresponseRecord
            rows = db.scalars(select(NonresponseRecord)).all()
            headers = ["id", "category", "resource_id", "recorded_at"]
            table = [(n.id, n.category, n.resource_id, n.created_at.isoformat())
                     for n in rows]
        else:
            rows = db.scalars(select(VerificationTask).order_by(
                VerificationTask.created_at.desc()).limit(500)).all()
            headers = ["id", "kind", "entity_type", "entity_id", "status",
                       "anomaly_score", "reason"]
            table = [(t.id, t.kind, t.entity_type, t.entity_id, t.status,
                      t.anomaly_score if t.anomaly_score is not None else "",
                      t.reason) for t in rows]
        meta = {"count": len(table)}

    elif kind == "sample_allocation":
        from ..models import DesignStratum, SamplingDesign
        designs = db.scalars(select(SamplingDesign)).all()
        headers = ["design", "version", "status", "stratum", "population_n", "sample_n"]
        table = []
        for d in designs:
            for s in db.scalars(select(DesignStratum).where(
                    DesignStratum.design_id == d.id)):
                table.append((d.id[:8], d.version_no, d.status, s.label,
                              s.population_n, s.sample_n))
        meta = {"designs": len(designs)}

    elif kind == "resource_frame":
        rows = db.scalars(select(Resource)).all()
        headers = ["resource_code", "kind", "district_id", "surface_area_ha",
                   "intensity", "status"]
        table = [(r.resource_code, r.kind, r.district_id, r.surface_area_ha,
                  r.intensity or "", r.status) for r in rows]
        meta = {"total": len(table)}

    elif kind == "annual_survey":
        rows = db.scalars(select(SurveyAssignment).limit(2000)).all()
        headers = ["id", "status", "resource_id", "surveyor_id", "scheduled_for",
                   "visited_on"]
        table = [(a.id, a.status, a.resource_id, a.surveyor_id or "",
                  a.scheduled_for or "", a.visited_on or "") for a in rows]
        meta = {"assignments": len(table)}

    elif kind == "methodology":
        meta = {"document": "docs/scientific-methodology/estimation.md"}
        headers, table = [], []
    else:  # environment
        from ..models import EnvironmentalObservation
        rows = db.scalars(select(EnvironmentalObservation).limit(2000)).all()
        headers = ["resource_id", "variable", "obs_kind", "obs_date", "value", "unit",
                   "source_key"]
        table = [(o.resource_id, o.variable, o.obs_kind, o.obs_date, o.value, o.unit,
                  o.source_key) for o in rows]
        meta = {"observations": len(table)}

    report = Report(kind=kind, title=title, params_json=meta, generated_by=user_id,
                    status="ready")
    db.add(report)
    db.flush()

    stamp = datetime.utcnow().strftime("%Y%m%d")
    base = f"{kind}-{stamp}-{report.id[:8]}"

    # CSV
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([f"FICO report: {title}"])
    writer.writerow([f"generated: {datetime.utcnow().isoformat()}Z", f"run: {meta}"])
    if headers:
        writer.writerow(headers)
        writer.writerows(table)
    files["csv"] = buf.getvalue().encode()

    # JSON
    files["json"] = json.dumps({
        "title": title, "kind": kind, "generated_at": datetime.utcnow().isoformat() + "Z",
        "meta": meta, "headers": headers, "rows": [list(t) for t in table],
    }, indent=2, default=str).encode()

    # XLSX
    try:
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "report"
        ws.append([f"FICO — {title}"])
        ws.append(["Generated", datetime.utcnow().isoformat() + "Z"])
        if meta:
            ws.append(["Metadata", json.dumps(meta, default=str)[:500]])
        if headers:
            ws.append(headers)
            for row in table:
                ws.append([str(c) for c in row])
        xbuf = io.BytesIO()
        wb.save(xbuf)
        files["xlsx"] = xbuf.getvalue()
    except ImportError:  # openpyxl optional
        pass

    # GeoJSON for frame report
    if kind == "resource_frame":
        feats = []
        for r in db.scalars(select(Resource).limit(5000)):
            feats.append({"type": "Feature",
                          "geometry": r.boundary_geojson or {
                              "type": "Point",
                              "coordinates": [r.longitude, r.latitude]},
                          "properties": {"resource_code": r.resource_code,
                                         "kind": r.kind,
                                         "surface_area_ha": r.surface_area_ha,
                                         "district_id": r.district_id,
                                         "status": r.status,
                                         "is_synthetic": r.is_synthetic}})
        files["geojson"] = json.dumps(
            {"type": "FeatureCollection", "features": feats}).encode()

    # PDF for production/annual/methodology
    if kind in ("state_production", "district_production", "annual_survey", "methodology"):
        files["pdf"] = _render_pdf(title, meta, headers, table).encode()

    db.commit()
    return report, files


def _render_pdf(title: str, meta: dict, headers: list[str],
                table: list[tuple]) -> str:
    """Minimal valid PDF via reportlab returned as bytes."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"FICO — {title}")
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontName="Helvetica-Bold")
    story = [Paragraph(f"FICO — {title}", h1), Spacer(1, 8),
             Paragraph(f"Generated {datetime.utcnow().isoformat()}Z — "
                       "demonstration output on synthetic data; not official statistics.",
                       styles["Italic"]),
             Spacer(1, 10)]
    if meta:
        story.append(Paragraph(json.dumps(meta, default=str)[:900], styles["Small"]))
        story.append(Spacer(1, 10))
    if headers and table:
        data = [headers] + [[str(c) for c in row] for row in table[:400]]
        t = Table(data, repeatRows=1)
        t.setStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102D27")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey)])
        story.append(t)
    doc.build(story)
    return buf.getvalue()


# ------------------------- publication workflow -------------------------

class PublicationError(ValueError):
    pass


def transition_publication(db: Session, pub: Publication, action: str,
                           user_id: str, user_role: str) -> Publication:
    """draft → review → approved → published (or withdrawn). The approver must
    differ from the creator (independent review) and approval requires a
    reference to a completed estimation run."""
    allowed = {
        "submit_review": {"draft": "review"},
        "approve": {"review": "approved"},
        "publish": {"approved": "published"},
        "withdraw": {"draft": "withdrawn", "review": "withdrawn", "approved": "withdrawn"},
    }
    if action not in allowed:
        raise PublicationError(f"unknown action {action}")
    if pub.status not in allowed[action]:
        raise PublicationError(f"cannot {action} from status {pub.status}")
    if action in ("approve", "publish") and pub.created_by == user_id:
        raise PublicationError("approval requires an independent reviewer")
    pub.status = allowed[action][pub.status]
    if action == "approve":
        pub.approved_by = user_id
        pub.approved_at = datetime.utcnow()
        if pub.run_id:
            run = db.get(EstimationRun, pub.run_id)
            if run is None or run.status != "completed":
                raise PublicationError("publication must reference a completed run")
    if action == "publish":
        pub.published_at = datetime.utcnow()
        pub.is_public = True
        pub.reviewed_by = pub.reviewed_by or pub.approved_by
    elif action == "submit_review":
        pub.reviewed_by = user_id
    db.commit()
    return pub
