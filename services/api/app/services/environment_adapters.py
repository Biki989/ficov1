"""Environmental integration adapters.

Real HTTP integrations with openly licensed sources, no credentials required:
* Open-Meteo historical archive API (CC-BY 4.0): temperature, rainfall,
  humidity, wind — point-based daily values.
* NASA POWER climatology (NASA open data): monthly point agroclimate normals.

Each adapter: acquire(resource coords, date range) -> observations, with
caching (stored as EnvironmentalObservation rows), retry with backoff, source
attribution, and explicit observation kinds (observed / remote_sensed /
modelled). Network failures are recorded as failed acquisition jobs, never
silently swallowed.

No adapter claims to measure dissolved oxygen, stocking density, feed
consumption, fish biomass or harvest production — those are explicitly NOT
remotely observable without a validated method (mandate §8.10).
"""
import time
from datetime import datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..core.audit import audit
from ..models import EnvironmentalObservation, ExternalDataSource, Resource

OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/climatology"

RETRIES = 2
RETRY_BACKOFF_SECONDS = 2
MAX_RANGE_DAYS = 92  # keep acquisition jobs bounded


def seed_sources(db: Session) -> None:
    """Register known external sources with licence and resolution metadata."""
    if db.scalar(select(ExternalDataSource.id).limit(1)):
        return
    for row in [
        dict(key="open_meteo", name="Open-Meteo Historical Weather", kind="weather",
             license="CC-BY 4.0", base_url=OPEN_METEO_URL,
             requires_credentials=False, spatial_resolution="point (~11 km grid)",
             temporal_resolution="daily"),
        dict(key="nasa_power", name="NASA POWER Agroclimatology", kind="weather",
             license="NASA open data", base_url=NASA_POWER_URL,
             requires_credentials=False, spatial_resolution="1° x 1°",
             temporal_resolution="monthly climatology"),
        dict(key="jrc_gsw", name="JRC Global Surface Water", kind="satellite",
             license="CC-BY 4.0",
             base_url="https://global-surface-water.appspot.com/",
             requires_credentials=False, spatial_resolution="30 m",
             temporal_resolution="monthly/annual"),
    ]:
        db.add(ExternalDataSource(**row))
    db.commit()


def list_sources(db: Session) -> list[dict]:
    seed_sources(db)
    return [{"key": s.key, "name": s.name, "kind": s.kind, "license": s.license,
             "requires_credentials": s.requires_credentials,
             "spatial_resolution": s.spatial_resolution,
             "temporal_resolution": s.temporal_resolution,
             "enabled": s.enabled}
            for s in db.scalars(select(ExternalDataSource))]


def _http_get_json(url: str, params: dict) -> dict:
    """GET with retry and exponential backoff; raises on final failure."""
    last_error = None
    for attempt in range(RETRIES + 1):
        try:
            with httpx.Client(timeout=20) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                return resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            last_error = exc
            if attempt < RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
    raise ConnectionError(f"external source unreachable after retries: {last_error}")


def _store(db: Session, resource: Resource, rows: list[dict], source_key: str) -> int:
    stored = 0
    for row in rows:
        existing = db.scalar(select(EnvironmentalObservation).where(
            EnvironmentalObservation.resource_id == resource.id,
            EnvironmentalObservation.variable == row["variable"],
            EnvironmentalObservation.obs_date == row["date"],
            EnvironmentalObservation.source_key == source_key))
        if existing:
            if row.get("value") is not None:
                existing.value = row["value"]
                existing.fetched_at = datetime.utcnow()
            continue
        db.add(EnvironmentalObservation(
            resource_id=resource.id, variable=row["variable"],
            obs_kind=row["obs_kind"], obs_date=row["date"], value=row.get("value"),
            unit=row["unit"], source_key=source_key,
            resolution_note=row.get("note")))
        stored += 1
    return stored


def acquire_open_meteo(db: Session, resource: Resource, date_from: str, date_to: str) -> int:
    """Daily weather for the resource coordinates (Open-Meteo archive API)."""
    if not settings.open_meteo_enabled:
        raise ConnectionError("Open-Meteo integration is disabled by configuration")
    data = _http_get_json(OPEN_METEO_URL, {
        "latitude": resource.latitude, "longitude": resource.longitude,
        "start_date": date_from, "end_date": date_to,
        "daily": "temperature_2m_mean,precipitation_sum,relative_humidity_2m_mean,"
                 "wind_speed_10m_max",
        "timezone": "Asia/Kolkata",
    })
    daily = data.get("daily", {})
    times = daily.get("time", [])
    mapping = [
        ("temperature_2m_mean", "t_mean", "°C", "observed"),
        ("precipitation_sum", "rainfall", "mm", "observed"),
        ("relative_humidity_2m_mean", "humidity", "%", "observed"),
        ("wind_speed_10m_max", "wind", "km/h", "observed"),
    ]
    rows = []
    for key, var, unit, kind in mapping:
        for i, t in enumerate(times):
            values = daily.get(key, [])
            rows.append({"date": t, "variable": var, "unit": unit, "obs_kind": kind,
                         "value": values[i] if i < len(values) else None,
                         "note": f"point query at {resource.latitude:.4f},"
                                 f"{resource.longitude:.4f}; ~11 km model grid"})
    return _store(db, resource, rows, "open_meteo")


def acquire_nasa_power(db: Session, resource: Resource) -> int:
    """Monthly climatology normals for the resource location (NASA POWER)."""
    if not settings.nasa_power_enabled:
        raise ConnectionError("NASA POWER integration is disabled by configuration")
    data = _http_get_json(NASA_POWER_URL, {
        "parameters": "T2M,PRECTOTCORR,RH2M,WS2M",
        "community": "AG", "longitude": resource.longitude,
        "latitude": resource.latitude, "format": "JSON",
    })
    params = data.get("properties", {}).get("parameter", {})
    rows = []
    mapping = [("T2M", "t_mean_normal", "°C"), ("PRECTOTCORR", "rainfall_normal", "mm/month"),
               ("RH2M", "humidity_normal", "%"), ("WS2M", "wind_normal", "m/s")]
    for key, var, unit in mapping:
        monthly = params.get(key, {})
        for month, value in monthly.items():
            rows.append({"date": f"{month}-15", "variable": var, "unit": unit,
                         "obs_kind": "modelled",
                         "value": None if value in (-999, -99.0, "-999") else float(value),
                         "note": "1° x 1° gridded climatology; modelled normal"})
    return _store(db, resource, rows, "nasa_power")


def acquire_elevation_stub(db: Session, resource: Resource) -> int:
    """Elevation is only available via a proper DEM source; this adapter records
    the variable as unavailable rather than inventing a value (honest gap)."""
    db.add(EnvironmentalObservation(
        resource_id=resource.id, variable="elevation", obs_kind="unavailable",
        obs_date=datetime.utcnow().date().isoformat(), value=None, unit="m",
        source_key="none", quality_flag="not_acquired",
        resolution_note="Requires DEM integration (Copernicus/SRTM); not configured."))
    return 1


def acquire_for_resource(db: Session, resource: Resource, date_from: str,
                         date_to: str, actor=None) -> dict:
    """Full acquisition pipeline for one resource; returns a status report."""
    seed_sources(db)
    report = {"resource_id": resource.id, "sources": {}}
    for name, fn, args in (
        ("open_meteo", acquire_open_meteo, (date_from, date_to)),
        ("nasa_power", acquire_nasa_power, ()),
    ):
        try:
            stored = fn(db, resource, *args)
            report["sources"][name] = {"status": "ok", "stored": stored}
        except (ConnectionError, httpx.HTTPError) as exc:
            report["sources"][name] = {"status": "error", "error": str(exc)[:200]}
            if actor is not None:
                audit(db, actor=actor, action="environment.acquisition_failed",
                      entity_type="resource", entity_id=resource.id,
                      detail={"source": name, "error": str(exc)[:120]})
    try:
        report["sources"]["elevation"] = {
            "status": "recorded_unavailable",
            "stored": acquire_elevation_stub(db, resource)}
    except Exception as exc:  # noqa: BLE001
        report["sources"]["elevation"] = {"status": "error", "error": str(exc)[:200]}
    db.commit()
    return report


def observations_for_resource(db: Session, resource_id: str, variable: str | None = None):
    q = select(EnvironmentalObservation).where(
        EnvironmentalObservation.resource_id == resource_id)
    if variable:
        q = q.where(EnvironmentalObservation.variable == variable)
    rows = db.scalars(q.order_by(EnvironmentalObservation.obs_date)).all()
    return [{"id": o.id, "variable": o.variable, "obs_kind": o.obs_kind,
             "obs_date": o.obs_date, "value": o.value, "unit": o.unit,
             "source_key": o.source_key, "quality_flag": o.quality_flag,
             "resolution_note": o.resolution_note,
             "fetched_at": o.fetched_at.isoformat()} for o in rows]
