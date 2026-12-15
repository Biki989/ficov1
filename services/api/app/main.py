"""FICO API entrypoint — FastAPI application assembly."""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import os

from .config import settings
from .core.errors import AppError, app_error_handler
from .db import create_all
from .routers import (admin, auth, environment, estimation, evidence, harvest,
                      intelligence, meta, notifications, public, reports,
                      resources, sampling, surveys, sync, verification, frames)

app = FastAPI(
    title="FICO API",
    version=settings.version,
    description="Fisheries Intelligence, Scientific Survey and Aquaculture "
                "Production Estimation Platform — challenge NESFIC-D-32 (Assam). "
                "All statistical endpoints are computed from stored records; "
                "demonstration data is clearly labelled as synthetic.",
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Correlation-Id", "Content-Disposition"],
)

app.add_exception_handler(AppError, app_error_handler)


@app.middleware("http")
async def secure_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'"
    return response


# Routers
API = "/api/v1"
app.include_router(meta.router, prefix=API)
app.include_router(auth.router, prefix=API)
app.include_router(resources.router, prefix=API)
app.include_router(frames.router, prefix=API)
app.include_router(sampling.router, prefix=API)
app.include_router(surveys.router, prefix=API)
app.include_router(harvest.router, prefix=API)
app.include_router(verification.router, prefix=API)
app.include_router(estimation.router, prefix=API)
app.include_router(environment.router, prefix=API)
app.include_router(intelligence.router, prefix=API)
app.include_router(reports.router, prefix=API)
app.include_router(notifications.router, prefix=API)
app.include_router(sync.router, prefix=API)
app.include_router(admin.router, prefix=API)
app.include_router(public.router, prefix=API)
app.include_router(evidence.router, prefix=API)


@app.on_event("startup")
def startup() -> None:
    """Create tables in development/test; production must run Alembic."""
    if settings.environment != "production" and settings.auto_create_tables:
        create_all()
    from .services.environment_adapters import seed_sources
    if settings.environment != "production":
        from .db import SessionLocal
        with SessionLocal() as db:
            seed_sources(db)


# Serve generated evidence in dev (authorised downloads go through /evidence)
os.makedirs("evidence-store", exist_ok=True)
app.mount("/evidence-store", StaticFiles(directory="evidence-store"), name="evidence-store")
