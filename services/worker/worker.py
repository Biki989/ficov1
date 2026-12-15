"""FICO background worker.

Consumes rows from the shared `background_jobs` table (no Redis dependency
for local operation; docker-compose provides Redis for the production path).
Handles: estimation runs, environmental acquisition, report pre-generation.

Run:  python worker.py            (from services/worker)
"""
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1] / "api"
sys.path.insert(0, str(API_DIR))

from app.db import SessionLocal, create_all  # noqa: E402
from app.models import BackgroundJob, JobStatus  # noqa: E402

POLL_SECONDS = 5


def process_job(db, job: BackgroundJob) -> None:
    kind = job.kind
    payload = job.payload_json or {}
    if kind == "estimation":
        from app.services.estimation_service import run_estimation
        run_id = payload.get("run_id")
        design_id = payload.get("design_id")
        if run_id:
            from app.models import EstimationRun, RunStatus
            run = db.get(EstimationRun, run_id)
            if run and run.status == "pending":
                run.status = RunStatus.running.value
                db.commit()
        run_estimation(db, design_id, payload.get("domain", "state"))
    elif kind == "environment":
        from app.models import Resource
        from app.services.environment_adapters import acquire_for_resource
        resource = db.get(Resource, payload["resource_id"])
        if resource is None:
            raise ValueError("resource not found")
        acquire_for_resource(db, resource, payload.get("date_from", "2025-06-01"),
                             payload.get("date_to", "2025-08-31"))
    elif kind == "report":
        from app.services.report_service import generate_report
        generate_report(db, payload["kind"], payload.get("params", {}), None)
    else:
        raise ValueError(f"unknown job kind {kind}")


def run_loop() -> None:
    create_all()
    print("FICO worker started; polling for background jobs…")
    while True:
        try:
            with SessionLocal() as db:
                job = db.query(BackgroundJob).filter(
                    BackgroundJob.status.in_(["queued", "failed"]),
                    BackgroundJob.attempts < BackgroundJob.max_attempts,
                ).order_by(BackgroundJob.created_at).first()
                if job is None:
                    time.sleep(POLL_SECONDS)
                    continue
                job.status = JobStatus.running.value
                job.attempts += 1
                job.started_at = datetime.now(timezone.utc)
                db.commit()
                try:
                    process_job(db, job)
                    job.status = JobStatus.done.value
                    job.finished_at = datetime.now(timezone.utc)
                    db.commit()
                    print(f"[worker] job {job.id} ({job.kind}) done")
                except Exception as exc:  # noqa: BLE001 — worker must survive
                    job.error = f"{exc}\n{traceback.format_exc()[-1500:]}"
                    if job.attempts >= job.max_attempts:
                        job.status = JobStatus.failed.value
                        job.finished_at = datetime.now(timezone.utc)
                    else:
                        job.status = JobStatus.queued.value  # retry with backoff
                        job.run_at = datetime.now(timezone.utc) + timedelta(
                            seconds=2 ** job.attempts * 5)
                    db.commit()
                    print(f"[worker] job {job.id} ({job.kind}) attempt "
                          f"{job.attempts} failed: {exc}")
        except KeyboardInterrupt:
            print("worker stopped")
            break
        except Exception as exc:  # noqa: BLE001
            print(f"[worker] loop error: {exc}")
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    run_loop()
