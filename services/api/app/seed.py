"""Deterministic synthetic demonstration data for FICO (mandate §18).

Generates a scientifically coherent Assam-like aquaculture scenario:
* 3 illustrative pilot districts, 1,200+ ponds/tanks, multiple size classes,
  farming intensities, species and management practices.
* Realistic relationships: production responds to surface area, intensity,
  district agro-ecology and management; partial harvests, self-consumption and
  nonresponse are represented.
* Everything is flagged is_synthetic=True and demo accounts exist only in
  demonstration mode (config.demo_guard refuses seeding in production).

Run:  python -m app.seed            (from services/api)
"""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import delete, select, func
from sqlalchemy.orm import Session

from .config import settings
from .core.security import hash_password
from .db import engine
from .models import (DesignStratum, FarmerProfile, Farm, FeedingRecord,
                     HarvestEvent, HarvestLine, Notification, Region, Resource,
                     ResourceFrame, FrameMembership, SampleSelection, SamplingDesign,
                     Species, StockingEvent, SurveyAssignment, SurveyCycle,
                     SurveyResponse, User, VerificationTask, QuestionnaireVersion)
from .models import Base

SPECIES = [
    ("rohu", "Rohu", "ৰুহু", "Labeo rohita"),
    ("catla", "Catla", "কটলা", "Gibelion catla"),
    ("mrigal", "Mrigal", "মৃগাল", "Cirrhinus mrigala"),
    ("grass_carp", "Grass carp", "ঘাঁই মাছ", "Ctenopharyngodon idella"),
    ("silver_carp", "Silver carp", "চিলভাৰ কাৰ্প", "Hypophthalmichthys molitrix"),
    ("common_carp", "Common carp", "কমন কাৰ্প", "Cyprinus carpio"),
]

DISTRICTS = [
    # code, name, lat range, lon range (synthetic locations inside Assam-like bbox)
    ("D-KAM", "Kamrup (demo)", (26.05, 26.45), (91.52, 91.95)),
    ("D-NGA", "Nagaon (demo)", (25.95, 26.40), (92.55, 93.05)),
    ("D-JOR", "Jorhat (demo)", (26.35, 26.80), (94.05, 94.45)),
]

DEMO_USERS = [
    ("admin@fico.demo", "FICO Super Admin", "super_admin", None),
    ("state@fico.demo", "State Fisheries Administrator", "state_admin", None),
    ("statistician@fico.demo", "Senior Statistician", "statistician", None),
    ("researcher@fico.demo", "Fisheries Researcher", "researcher", None),
    ("verifier@fico.demo", "Verification Officer", "verification_officer", None),
    ("verifier2@fico.demo", "Verification Officer 2", "verification_officer", None),
    ("dofficer.kamrup@fico.demo", "District Officer — Kamrup", "district_officer", "D-KAM"),
    ("dofficer.nagaon@fico.demo", "District Officer — Nagaon", "district_officer", "D-NGA"),
    ("dofficer.jorhat@fico.demo", "District Officer — Jorhat", "district_officer", "D-JOR"),
    ("surveyor1@fico.demo", "Field Surveyor 1", "field_surveyor", "D-KAM"),
    ("surveyor2@fico.demo", "Field Surveyor 2", "field_surveyor", "D-KAM"),
    ("surveyor3@fico.demo", "Field Surveyor 3", "field_surveyor", "D-NGA"),
    ("surveyor4@fico.demo", "Field Surveyor 4", "field_surveyor", "D-NGA"),
    ("surveyor5@fico.demo", "Field Surveyor 5", "field_surveyor", "D-JOR"),
    ("surveyor6@fico.demo", "Field Surveyor 6", "field_surveyor", "D-JOR"),
    ("farmer@fico.demo", "Demo Farmer (Bora)", "farmer", None),
]

DEMO_PASSWORD = "FicoDemo2026!"  # demonstration only — disabled in production


def reset(db: Session) -> None:
    """Drop and recreate all tables (development reset)."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def seed_reference(db: Session) -> None:
    """Seed minimal reference data (regions, species, questionnaires) without
    wiping existing rows — used by the test suite and fresh deployments."""
    if not db.scalar(select(func.count(Region.id))):
        _seed_regions_species(db)
    from .models import User as _User
    admin = db.scalar(select(_User).where(_User.role == "super_admin"))
    if admin is None:
        admin = _User(email="seed-admin@fico.local", full_name="Seed Admin",
                      password_hash=hash_password(DEMO_PASSWORD), role="super_admin")
        db.add(admin)
        db.flush()
    if not db.scalar(select(func.count(QuestionnaireVersion.id))):
        _seed_questionnaires(db, {"admin@fico.demo": admin})
    db.commit()


def generate(db: Session, n_resources: int = 1200, seed: int = 20260101) -> dict:
    rng = random.Random(seed)
    nprng = np.random.default_rng(seed)
    started = datetime.now(timezone.utc)

    reset(db)
    _seed_regions_species(db)
    users = _seed_users(db)
    farms = _seed_farms(db, users, rng)
    resources = _seed_resources(db, farms, users, n_resources, rng, nprng)
    _seed_stocking_feeding(db, resources, users, rng)
    _seed_questionnaires(db, users)
    harvest_stats = _seed_harvests(db, resources, users, rng, nprng)
    pipeline = _seed_sampling_pipeline(db, resources, users, rng)
    verification = _seed_verification(db, rng)

    db.commit()
    return {
        "resources": len(resources),
        "users": len(users),
        "harvest_events": harvest_stats["events"],
        "harvest_weight_kg": harvest_stats["total_kg"],
        "sampled": pipeline["selected"],
        "visits_approved": pipeline["approved"],
        "visits_nonresponse": pipeline["nonresponse"],
        "verification_tasks": verification,
        "duration_s": (datetime.now(timezone.utc) - started).total_seconds(),
    }


def _seed_regions_species(db: Session) -> None:
    state = Region(level="state", name="Assam (demo context)", code="IN-AS",
                   is_synthetic=True, centroid_lat=26.2, centroid_lon=92.9)
    db.add(state)
    db.flush()
    for code, name, (lat0, lat1), (lon0, lon1) in DISTRICTS:
        d = Region(level="district", name=name, code=code, parent_id=state.id,
                    is_synthetic=True,
                    centroid_lat=(lat0 + lat1) / 2, centroid_lon=(lon0 + lon1) / 2,
                    boundary_geojson={"type": "Polygon", "coordinates": [[
                        [lon0, lat0], [lon1, lat0], [lon1, lat1], [lon0, lat1],
                        [lon0, lat0]]]})
        db.add(d)
        db.flush()
        for b in range(2):
            blk = Region(level="block", name=f"Demo Block {b + 1} — {name}",
                         code=f"{code}-B{b + 1}", parent_id=d.id, is_synthetic=True)
            db.add(blk)
            db.flush()
            for v in range(3):
                db.add(Region(level="village", name=f"Demo Village {b + 1}.{v + 1} — {name}",
                              code=f"{code}-B{b + 1}-V{v + 1}", parent_id=blk.id,
                              is_synthetic=True))
    for code, en, asm, sci in SPECIES:
        db.add(Species(code=code, name_english=en, name_assamese=asm,
                       name_scientific=sci))
    db.flush()


def _seed_users(db: Session) -> dict[str, User]:
    district_ids = {r.code: r.id for r in db.scalars(
        select(Region).where(Region.level == "district"))}
    users: dict[str, User] = {}
    for email, name, role, district in DEMO_USERS:
        u = User(email=email, full_name=name,
                 password_hash=hash_password(DEMO_PASSWORD), role=role,
                 district_id=district_ids.get(district),
                 is_active=True, language="en")
        db.add(u)
        users[email] = u
    # a public visitor account
    u = User(email="public@fico.demo", full_name="Public Visitor (demo)",
             password_hash=hash_password(DEMO_PASSWORD), role="public_visitor")
    db.add(u)
    users["public@fico.demo"] = u
    db.flush()
    return users


def _seed_farms(db: Session, users: dict, rng) -> dict[str, Farm]:
    districts = list(db.scalars(select(Region).where(Region.level == "district")))
    villages = list(db.scalars(select(Region).where(Region.level == "village")))
    farms: dict[str, Farm] = {}
    farmer_names = ["Bora", "Bhuyan", "Saikia", "Baruah", "Gogoi", "Hazarika",
                    "Bhattacharya", "Nath", "Deka", "Kalita"]
    for i in range(140):
        district = rng.choice(districts)
        village = rng.choice([v for v in villages if v.code.startswith(district.code)])
        if i == 0:
            farmer_user = users["farmer@fico.demo"]
            name = "Demo Farmer (Bora)"
        else:
            farmer_user = None
            name = f"{rng.choice(farmer_names)} Farm {i:03d} (synthetic)"
        fp = FarmerProfile(full_name=name, district_id=district.id,
                           village_id=village.id, user_id=farmer_user.id if farmer_user else None,
                           consent_given_at=datetime.now(timezone.utc) if farmer_user else None)
        db.add(fp)
        db.flush()
        farm = Farm(name=f"{name} farm", farmer_id=fp.id, district_id=district.id)
        db.add(farm)
        db.flush()
        farms[farm.id] = farm
        if farmer_user:
            farms["@" + fp.id] = farm  # demo-farmer alias (never used as FK)
    return farms


def _seed_resources(db: Session, farms: dict, users: dict, n: int,
                    rng, nprng) -> list[Resource]:
    districts = {r.code: r for r in db.scalars(
        select(Region).where(Region.level == "district"))}
    blocks = list(db.scalars(select(Region).where(Region.level == "block")))
    species_ids = [s.id for s in db.scalars(select(Species))]
    species_weights = [0.30, 0.18, 0.16, 0.14, 0.12, 0.10]

    per_district = n // len(DISTRICTS)
    resources: list[Resource] = []
    idx = 0
    farm_ids = [k for k in farms.keys() if not k.startswith("@")]
    for code, name, (lat0, lat1), (lon0, lon1) in DISTRICTS:
        district = districts[code]
        d_blocks = [b for b in blocks if b.code.startswith(code)]
        for _ in range(per_district):
            idx += 1
            # size class: small (<0.2 ha), medium (0.2–1), large (>1 ha)
            klass = rng.choices(["small", "medium", "large"], weights=[0.55, 0.33, 0.12])[0]
            area = {"small": nprng.uniform(0.04, 0.2),
                    "medium": nprng.uniform(0.2, 1.0),
                    "large": nprng.uniform(1.0, 4.0)}[klass]
            intensity = rng.choices(["extensive", "semi_intensive", "intensive"],
                                    weights=[0.45, 0.40, 0.15])[0]
            lat = rng.uniform(lat0, lat1)
            lon = rng.uniform(lon0, lon1)
            farm = rng.choice(farm_ids)
            has_polygon = rng.random() < 0.4
            half_deg = math.sqrt(area) / 111 / 2 * rng.uniform(0.7, 1.4)
            boundary = None
            if has_polygon:
                boundary = {"type": "Polygon", "coordinates": [[
                    [lon - half_deg, lat - half_deg], [lon + half_deg, lat - half_deg],
                    [lon + half_deg, lat + half_deg], [lon - half_deg, lat + half_deg],
                    [lon - half_deg, lat - half_deg]]]}
            picks = nprng.choice(len(species_ids), size=rng.randint(2, 4), replace=False,
                                 p=species_weights)
            res = Resource(
                resource_code=f"AS-{idx:06d}", kind="pond" if rng.random() < 0.85 else "tank",
                status="registered",
                farm_id=farm, farmer_id=_farm_farmer(db, farm),
                district_id=district.id,
                block_id=rng.choice(d_blocks).id,
                name=f"Demo {rng.choice(['pond', 'tank'])} {idx:04d}",
                latitude=round(lat, 6), longitude=round(lon, 6),
                boundary_geojson=boundary,
                surface_area_ha=round(float(area), 4),
                avg_depth_m=round(rng.uniform(1.0, 2.8), 2),
                water_source=rng.choice(["rainfall", "groundwater", "canal", "mixed"]),
                ownership=rng.choices(["private_individual", "community", "government"],
                                      weights=[0.8, 0.15, 0.05])[0],
                intensity=intensity,
                species_json=[species_ids[p] for p in picks],
                stocking_density_per_ha=round(rng.uniform(2500, 12000)
                                              if intensity != "extensive"
                                              else rng.uniform(1500, 4000), 0),
                feed_practice=rng.choice(["none", "rice bran + mustard oilcake",
                                          "formulated feed", "farm-made feed"]),
                is_synthetic=True,
            )
            db.add(res)
            resources.append(res)
    db.flush()
    return resources


def _farm_farmer(db: Session, farm_id: str) -> str | None:
    farm = db.get(Farm, farm_id)
    return farm.farmer_id if farm else None


def _seed_stocking_feeding(db: Session, resources: list[Resource], users, rng) -> None:
    surveyor = users["surveyor1@fico.demo"]
    for i, res in enumerate(rng.sample(resources, k=min(300, len(resources)))):
        sp = res.species_json[0] if res.species_json else None
        if not sp:
            continue
        db.add(StockingEvent(
            client_uid=f"seed-stock-{i:05d}", resource_id=res.id, species_id=sp,
            stocked_on="2025-04-1{}".format(rng.randint(0, 9)),
            seed_count=int(res.surface_area_ha * (res.stocking_density_per_ha or 4000)),
            avg_seed_weight_g=round(rng.uniform(5, 40), 1),
            source_type=rng.choice(["hatchery", "govt_seed_farm", "own_broodstock"]),
            recorded_by=surveyor.id))
    for i, res in enumerate(rng.sample(resources, k=min(200, len(resources)))):
        db.add(FeedingRecord(
            client_uid=f"seed-feed-{i:05d}", resource_id=res.id,
            fed_on="2025-07-0{}".format(rng.randint(1, 9)),
            feed_type=rng.choice(["rice bran", "mustard oilcake", "formulated pellets"]),
            feed_quantity_kg=round(rng.uniform(1, 25), 1), recorded_by=None))
    db.flush()


def _seed_questionnaires(db: Session, users) -> None:
    admin = users["admin@fico.demo"]

    def q(kind: str, name: str, sections: list[dict]) -> None:
        db.add(QuestionnaireVersion(name=name, kind=kind, version_no=1,
                                    status="published",
                                    definition_json={"sections": sections},
                                    created_by=admin.id))

    q("baseline", "Baseline pond survey", [
        {"title": "Identification", "questions": [
            {"id": "pond_use", "type": "single_choice", "label": "Current use",
             "options": ["active", "seasonal", "abandoned"], "required": True},
            {"id": "ownership_confirm", "type": "single_choice",
             "label": "Ownership confirmed with farmer?",
             "options": ["yes", "no"], "required": True},
        ]},
        {"title": "Structure", "questions": [
            {"id": "area_check", "type": "number", "label": "Measured surface area (ha)",
             "unit": "ha", "min": 0.01, "max": 20, "required": True},
            {"id": "depth", "type": "number", "label": "Average depth (m)",
             "unit": "m", "min": 0.3, "max": 8, "required": True},
            {"id": "water_source", "type": "single_choice", "label": "Water source",
             "options": ["rainfall", "groundwater", "canal", "river", "mixed"]},
            {"id": "photo", "type": "photo", "label": "Pond photograph"},
        ]},
        {"title": "Management", "questions": [
            {"id": "intensity", "type": "single_choice", "label": "Farming intensity",
             "options": ["extensive", "semi_intensive", "intensive"], "required": True},
            {"id": "stocking_done", "type": "single_choice", "label": "Stocked this cycle?",
             "options": ["yes", "no"], "required": True},
            {"id": "stocking_when", "type": "date", "label": "Stocking date",
             "conditional_on": "stocking_done", "conditional_values": ["yes"]},
            {"id": "species_stocked", "type": "multiple_choice", "label": "Species stocked",
             "options": ["rohu", "catla", "mrigal", "grass_carp", "silver_carp",
                         "common_carp"],
             "conditional_on": "stocking_done", "conditional_values": ["yes"]},
        ]},
    ])
    q("periodic", "Periodic farm-management survey", [
        {"title": "Feeding", "questions": [
            {"id": "feed_days", "type": "number", "label": "Feeding days per month",
             "unit": "days", "min": 0, "max": 31},
            {"id": "feed_kg", "type": "number", "label": "Feed used per month (kg)",
             "unit": "kg", "min": 0, "max": 5000},
        ]},
        {"title": "Harvest outlook", "questions": [
            {"id": "expected_harvest", "type": "number",
             "label": "Expected harvest next 3 months (kg)", "unit": "kg", "min": 0},
        ]},
    ])
    q("harvest_observation", "Harvest observation", [
        {"title": "Event", "questions": [
            {"id": "event_date", "type": "date", "label": "Harvest date", "required": True},
            {"id": "event_type", "type": "single_choice", "label": "Harvest type",
             "options": ["partial", "complete"], "required": True},
            {"id": "weighed", "type": "single_choice", "label": "Weighed on scale?",
             "options": ["yes", "no"], "required": True},
            {"id": "weight", "type": "number", "label": "Total weight (kg)",
             "unit": "kg", "min": 0, "max": 100000, "required": True},
        ]},
    ])
    q("sample_weighing", "Sample weighing", [
        {"title": "Weighing", "questions": [
            {"id": "sample_count", "type": "number", "label": "Fish weighed",
             "unit": "count", "min": 1, "required": True},
            {"id": "sample_weight", "type": "number", "label": "Total sample weight (kg)",
             "unit": "kg", "min": 0.1, "required": True},
            {"id": "instrument", "type": "text", "label": "Scale model/ID", "required": True},
        ]},
    ])
    q("nonresponse", "Nonresponse record", [
        {"title": "Nonresponse", "questions": [
            {"id": "reason", "type": "single_choice", "label": "Reason",
             "options": ["refusal", "absent", "inaccessible", "ineligible", "other"],
             "required": True},
            {"id": "attempts", "type": "number", "label": "Contact attempts",
             "unit": "count", "min": 1, "required": True},
            {"id": "note", "type": "text", "label": "Additional note"},
        ]},
    ])
    q("resource_verification", "Resource verification", [
        {"title": "Verification", "questions": [
            {"id": "exists", "type": "single_choice", "label": "Resource exists as registered?",
             "options": ["yes", "no", "changed"], "required": True},
            {"id": "area_estimate", "type": "number", "label": "Estimated area (ha)",
             "unit": "ha", "min": 0.01, "max": 20},
            {"id": "photo", "type": "photo", "label": "Verification photograph"},
        ]},
    ])
    db.flush()


def _seed_harvests(db: Session, resources: list[Resource], users, rng, nprng) -> dict:
    """Historical harvest records with realistic production relationships."""
    species = list(db.scalars(select(Species)))
    district_code = {r.id: r.code for r in db.scalars(
        select(Region).where(Region.level == "district"))}
    events = 0
    total_kg = 0.0
    for res in resources:
        # production model: kg/ha by intensity, modulated by area (small ponds
        # are managed more intensively per ha), district and noise.
        base = {"extensive": 900, "semi_intensive": 1900, "intensive": 3400}[res.intensity]
        size_factor = 1.25 if res.surface_area_ha < 0.2 else (
            1.0 if res.surface_area_ha < 1.0 else 0.85)
        district_effect = {"D-KAM": 1.1, "D-NGA": 1.0, "D-JOR": 0.9}.get(
            district_code.get(res.district_id), 1.0)
        annual = base * size_factor * district_effect * res.surface_area_ha
        annual *= float(nprng.lognormal(0, 0.35))
        n_events = rng.choices([1, 2, 3, 4], weights=[0.25, 0.4, 0.25, 0.1])[0]
        remaining = annual
        for e in range(n_events):
            month = rng.choice([5, 6, 7, 8, 9, 10, 11, 12])
            day = rng.randint(1, 28)
            is_last = (e == n_events - 1)
            share = 1.0 if is_last else rng.uniform(0.2, 0.5)
            kg = round(min(remaining, annual * share), 1)
            if kg <= 0:
                continue
            remaining -= kg
            method = rng.choices(
                ["measured_scale", "farmer_reported", "surveyor_observed"],
                weights=[0.35, 0.5, 0.15])[0]
            ev = HarvestEvent(
                client_uid=f"seed-hv-{events:06d}", resource_id=res.id,
                event_type="partial" if not is_last or rng.random() > 0.15 else "complete",
                harvest_date=f"2025-{month:02d}-{day:02d}",
                measurement_method=method, total_weight_kg=kg,
                recorded_via="farmer" if method == "farmer_reported" else "survey",
                status="approved" if method != "farmer_reported" else "submitted",
            )
            db.add(ev)
            db.flush()
            # species composition over the event
            n_sp = rng.randint(1, min(3, len(res.species_json)))
            picks = rng.sample(res.species_json, k=n_sp)
            weights = nprng.dirichlet([2.0] * n_sp)
            for sp_id, w in zip(picks, weights):
                db.add(HarvestLine(
                    event_id=ev.id, species_id=sp_id,
                    weight_kg=round(kg * float(w), 2),
                    avg_length_cm=round(rng.uniform(22, 45), 1),
                    sample_count=rng.randint(5, 40),
                    dispositions=[{"disposition": d, "weight_kg": round(kg * float(w) * share, 2),
                                   "price_inr_per_kg": round(rng.uniform(120, 220), 0)}
                                  for d, share in _dispositions(rng)]))
            events += 1
            total_kg += kg
    db.flush()
    return {"events": events, "total_kg": round(total_kg, 1)}


def _dispositions(rng) -> list[tuple[str, float]]:
    out = []
    for d, w in [("farm_gate_sale", rng.uniform(0.5, 0.75)),
                 ("household_consumption", rng.uniform(0.1, 0.25)),
                 ("market_sale", rng.uniform(0.0, 0.2))]:
        if w > 0.02:
            out.append((d, w))
    s = sum(w for _, w in out) or 1.0
    return [(d, w / s) for d, w in out]


def _seed_sampling_pipeline(db: Session, resources: list[Resource], users, rng) -> dict:
    """Complete pipeline: frozen frame → cycle → design → sample → approval →
    assignments → simulated field completion → estimation run."""
    from .engines import sampling as sampler
    from .services.estimation_service import run_estimation

    frame = ResourceFrame(name="Pilot frame 2025-26", version_no=1, status="frozen",
                          definition_json={"districts": "all demo districts",
                                           "kinds": ["pond", "tank"]},
                          frozen_at=datetime.now(timezone.utc),
                          resource_count=len(resources))
    db.add(frame)
    db.flush()
    for res in resources:
        db.add(FrameMembership(frame_id=frame.id, resource_id=res.id,
                               stratum_label=f"{res.district_id}|{res.intensity}"))
    import hashlib, json as _json
    frame.frame_hash = hashlib.sha256(_json.dumps(
        {"frame": frame.id, "count": len(resources)}).encode()).hexdigest()

    cycle = SurveyCycle(name="Pilot survey cycle 2025-26", reporting_period="2025-26",
                        period_start="2025-04-01", period_end="2026-03-31",
                        status="active", frame_id=frame.id)
    db.add(cycle)
    db.flush()

    # strata: district x intensity
    groups: dict[str, list[str]] = {}
    for res in resources:
        label = f"{res.district_id}|{res.intensity}"
        groups.setdefault(label, []).append(res.id)
    alloc = sampler.resolve_allocation(
        strata_members=groups, total_n=300, method="proportional",
        target_rse_percent=None, variance_hints=None,
        min_per_stratum=2, nonresponse_allowance_pct=15)
    design = SamplingDesign(
        cycle_id=cycle.id, frame_id=frame.id, status="approved",
        estimator="stratified_srswor", allocation_method="proportional",
        random_seed=20260101, confidence_level=0.95, min_per_stratum=2,
        nonresponse_allowance_pct=15, selection_algorithm=sampler.SELECTION_ALGORITHM,
        approved_at=datetime.now(timezone.utc))
    db.add(design)
    db.flush()
    for label in sorted(groups):
        db.add(DesignStratum(design_id=design.id, label=label,
                             population_n=len(groups[label]), sample_n=alloc[label],
                             is_census=alloc[label] == len(groups[label])))
    rows = sampler.select_sample(groups, alloc, design.random_seed, min_per_stratum=2)
    for row in rows:
        db.add(SampleSelection(design_id=design.id, **{
            k: v for k, v in row.items() if k in (
                "resource_id", "stratum_label", "inclusion_probability",
                "sampling_weight", "status")}))
    db.flush()

    surveyors_by_district: dict[str, list[User]] = {}
    for u in users.values():
        if u.role == "field_surveyor" and u.district_id:
            surveyors_by_district.setdefault(u.district_id, []).append(u)
    district_of = {res.id: res.district_id for res in resources}

    approved = nonresponse = 0
    for i, row in enumerate(rows):
        res_id = row["resource_id"]
        district = district_of.get(res_id)
        surveyor = rng.choice(surveyors_by_district.get(district, list(users.values()))) \
            if district in surveyors_by_district else users["surveyor1@fico.demo"]
        visit = SurveyAssignment(
            client_uid=f"seed-assign-{i:05d}", cycle_id=cycle.id, design_id=design.id,
            resource_id=res_id, surveyor_id=surveyor.id, status="assigned",
            scheduled_for=f"2025-{rng.choice(['07', '08', '09'])}-{rng.randint(10, 27):02d}",
            priority=rng.choice(["normal", "high"]))
        db.add(visit)
        db.flush()
        outcome = rng.choices(["approved", "nonresponse", "pending"],
                              weights=[0.70, 0.10, 0.20])[0]
        res = db.get(Resource, res_id)
        visit.gps_lat = res.latitude + rng.uniform(-0.001, 0.001)
        visit.gps_lon = res.longitude + rng.uniform(-0.001, 0.001)
        visit.gps_accuracy_m = round(rng.uniform(3, 12), 1)
        if outcome == "approved":
            visit.status = "approved"
            visit.visited_on = visit.scheduled_for
            approved += 1
        elif outcome == "nonresponse":
            visit.status = "nonresponse"
            visit.nonresponse_reason = rng.choice(["absent", "refusal", "inaccessible"])
            approved += 0  # nonresponse counts separately
            nonresponse += 1
        else:
            visit.status = "assigned"
        db.flush()

    run = run_estimation(db, design.id, "state")
    return {"selected": len(rows), "approved": approved, "nonresponse": nonresponse,
            "run_id": run.id, "run_status": run.status}


def _seed_verification(db: Session, rng) -> int:
    """A few open tasks so the Verification Centre is not empty."""
    events = db.scalars(select(HarvestEvent).where(
        HarvestEvent.measurement_method == "farmer_reported")).all()
    for e in rng.sample(events, k=min(8, len(events))):
        db.add(VerificationTask(
            kind="missing_measurement", entity_type="harvest_event", entity_id=e.id,
            reason="Farmer-reported without scale measurement; sample weighing "
                   "recommended at next visit."))
    db.flush()
    return int(db.scalar(select(func.count(VerificationTask.id))) or 0)


def main() -> None:
    from .db import SessionLocal
    with SessionLocal() as db:
        stats = generate(db)
    print("FICO demonstration data generated:")
    for key, val in stats.items():
        print(f"  {key}: {val}")


if __name__ == "__main__":
    main()
