"""FICO Intelligence: AI-assisted, read-only analytics workspace.

Provider-independent interface:
* If an Ollama server or an OpenAI-compatible endpoint is configured, queries
  are answered with the LLM over a compact, permission-scoped context.
* Without any LLM, a deterministic statistics-backed summariser answers a set
  of structured intents so the workspace always works offline (mandate §8.11).

The assistant never mutates records and never publishes official statistics;
it only reads aggregates already computed by the statistical engine.
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..core.audit import audit
from ..core.deps import get_current_user, require_government
from ..db import get_db
from ..models import (EstimationRun, HarvestEvent, NonresponseRecord, Resource,
                      StatisticalResult, SurveyAssignment, User, VerificationTask)
import httpx

router = APIRouter(prefix="/intelligence", tags=["intelligence"])


class IntelligenceQueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=600)


@router.get("/status")
def status(user: User = Depends(get_current_user)):
    return {
        "llm_configured": bool(settings.ollama_base_url or settings.llm_base_url),
        "provider": ("ollama" if settings.ollama_base_url else
                     "openai-compatible" if settings.llm_base_url else "deterministic"),
        "deterministic_fallback": True,
        "note": "The assistant is read-only; it cannot modify approved records "
                "or publish official statistics.",
    }


def _collect_context(db: Session) -> dict:
    """Compact, aggregate-only context for the assistant (no PII, no coords)."""
    run = db.scalar(select(EstimationRun).where(
        EstimationRun.status == "completed").order_by(
        EstimationRun.finished_at.desc()).limit(1))
    ctx: dict = {"resources": int(db.scalar(select(func.count(Resource.id))) or 0)}
    if run and run.result_json:
        st = run.result_json.get("state_total", {})
        ctx["latest_estimate"] = {
            "period": run.result_json.get("period"),
            "estimate_kg": st.get("estimate_kg"),
            "se_kg": st.get("standard_error_kg"),
            "ci_kg": [st.get("ci_lower_kg"), st.get("ci_upper_kg")],
            "rse_percent": st.get("rse_percent"),
            "respondency_by_stratum": st.get("respondency_by_stratum"),
            "districts": run.result_json.get("district_domains"),
            "species": run.result_json.get("species_domains"),
        }
    ctx["harvest_events"] = int(db.scalar(select(func.count(HarvestEvent.id))) or 0)
    ctx["visits"] = int(db.scalar(select(func.count(SurveyAssignment.id))) or 0)
    ctx["nonresponse"] = int(db.scalar(select(func.count(NonresponseRecord.id))) or 0)
    ctx["open_verification_tasks"] = int(db.scalar(select(func.count(
        VerificationTask.id)).where(VerificationTask.status == "open")) or 0)
    return ctx


DETERMINISTIC_INTENTS = {
    "district": "district_comparison",
    "compare": "district_comparison",
    "quality": "data_quality",
    "nonresponse": "nonresponse_summary",
    "anomaly": "anomaly_explanation",
    "production": "production_summary",
    "estimate": "production_summary",
    "total": "production_summary",
    "priorit": "survey_prioritisation",
}


def _deterministic_answer(question: str, ctx: dict) -> dict:
    q = question.lower()
    intent = next((v for k, v in DETERMINISTIC_INTENTS.items() if k in q), "general")

    if intent == "district_comparison" and ctx.get("latest_estimate"):
        dist = ctx["latest_estimate"].get("districts") or {}
        ranked = sorted(dist.items(), key=lambda kv: kv[1]["estimate_kg"], reverse=True)
        lines = ["District comparison from the latest estimation run:"]
        for name, v in ranked:
            rse = f", RSE {v['rse_percent']:.1f}%" if v.get("rse_percent") else ""
            lines.append(f"- {name}: {v['estimate_kg'] / 1000:.1f} t "
                         f"(95% CI {v['ci_lower_kg'] / 1000:.1f}–{v['ci_upper_kg'] / 1000:.1f} t"
                         f"{rse})")
        lines.append("Differences within overlapping confidence intervals are "
                     "not statistically significant.")
        return {"answer": "\n".join(lines), "citations": ["latest estimation run"],
                "intent": intent}

    if intent == "data_quality":
        return {"answer": (
            f"Data quality snapshot: {ctx['resources']} registered resources, "
            f"{ctx['harvest_events']} harvest events, {ctx['visits']} field visits, "
            f"{ctx['nonresponse']} nonresponse records and "
            f"{ctx['open_verification_tasks']} open verification tasks. High-value "
            "farmer-reported events should be prioritised for sample weighing."),
            "citations": ["database aggregates"], "intent": intent}

    if intent == "nonresponse_summary" and ctx.get("latest_estimate"):
        rows = ctx["latest_estimate"].get("respondency_by_stratum") or []
        worst = sorted(rows, key=lambda r: r["respondency_rate"])[:5]
        lines = ["Strata with the lowest respondency rates:"]
        for r in worst:
            lines.append(f"- {r['stratum']}: {r['responded']}/{r['sampled']} "
                         f"({r['respondency_rate']:.0%})")
        lines.append("Nonresponse is handled by the documented respondent-based "
                     "reweighting adjustment; see the methodology page.")
        return {"answer": "\n".join(lines), "citations": ["latest estimation run"],
                "intent": intent}

    if intent == "production_summary" and ctx.get("latest_estimate"):
        st = ctx["latest_estimate"]
        ci = st.get("ci_kg") or [None, None]
        return {"answer": (
            f"Estimated production for period {st['period']}: "
            f"{(st['estimate_kg'] or 0) / 1000:.1f} tonnes (95% CI "
            f"{(ci[0] or 0) / 1000:.1f}–{(ci[1] or 0) / 1000:.1f} t; SE "
            f"{(st['se_kg'] or 0) / 1000:.1f} t; RSE {st.get('rse_percent') or 0:.1f}%). "
            "This is a statistical estimate from sampled records, not a census "
            "total."), "citations": ["latest estimation run"], "intent": intent}

    if intent == "survey_prioritisation":
        return {"answer": (
            "Prioritise visits by: (1) sampled resources with no approved visit, "
            f"(2) strata with respondency below target ({ctx['nonresponse']} "
            "nonresponse records logged), (3) high-production farmers reporting "
            "without scale measurement awaiting sample weighing."),
            "citations": ["database aggregates"], "intent": intent}

    if intent == "anomaly_explanation":
        return {"answer": (
            "Anomaly scores rank records for review only — they never auto-reject "
            "farmer records. Open an item in the Verification Centre to compare "
            "the original observation with evidence, request clarification, or "
            "approve/reject with a documented reason."),
            "citations": ["verification workflow"], "intent": intent}

    return {"answer": (
        "Deterministic assistant (no LLM configured). Ask about: production "
        "estimates, district comparison, nonresponse, data quality, anomaly "
        "handling or visit prioritisation. Configure OLLAMA_BASE_URL or "
        "LLM_BASE_URL to enable generative answers over the same read-only "
        "context."), "citations": ["built-in intents"], "intent": intent}


def _llm_answer(question: str, ctx: dict) -> dict | None:
    """Optional generative path. Returns None when unavailable."""
    system = (
        "You are FICO Intelligence, a read-only analytics assistant for a "
        "fisheries survey platform. Use ONLY the JSON context provided. Never "
        "invent numbers. Cite the aggregate you used. If the context lacks the "
        "answer, say so. Output JSON: {answer, citations[], intent}.")
    try:
        if settings.ollama_base_url:
            resp = httpx.post(f"{settings.ollama_base_url}/api/generate", json={
                "model": settings.llm_model or "llama3",
                "prompt": f"{system}\n\nCONTEXT:\n{json.dumps(ctx, default=str)}\n\n"
                          f"QUESTION: {question}\nRespond with JSON only.",
                "stream": False}, timeout=60)
            resp.raise_for_status()
            text = resp.json().get("response", "")
        elif settings.llm_base_url:
            resp = httpx.post(f"{settings.llm_base_url}/chat/completions", json={
                "model": settings.llm_model or "gpt-4o-mini",
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content":
                              f"CONTEXT:\n{json.dumps(ctx, default=str)}\n\n"
                              f"QUESTION: {question}"}],
                "temperature": 0.2}, timeout=60,
                headers={"Authorization": f"Bearer {settings.llm_api_key}"}
                if settings.llm_api_key else {})
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
        else:
            return None
        try:
            parsed = json.loads(text)
            return {"answer": str(parsed.get("answer", text))[:2000],
                    "citations": parsed.get("citations", ["llm context"])[:5],
                    "intent": parsed.get("intent", "llm")}
        except json.JSONDecodeError:
            return {"answer": text[:2000], "citations": ["llm context"], "intent": "llm"}
    except (httpx.HTTPError, KeyError, ValueError):
        return None


@router.post("/query")
def query(payload: IntelligenceQueryIn,
          user: User = Depends(require_government),
          db: Session = Depends(get_db)):
    ctx = _collect_context(db)
    answer = None
    if settings.ollama_base_url or settings.llm_base_url:
        answer = _llm_answer(payload.question, ctx)  # falls through on failure
    if answer is None:
        answer = _deterministic_answer(payload.question, ctx)
    audit(db, actor=user, action="intelligence.query",
          detail={"intent": answer.get("intent")})
    db.commit()
    return {**answer, "read_only": True, "provider": status(user)["provider"]}
