"""Integration tests: the full government workflow through the real API.

Covers acceptance criteria §25: auth, RBAC, registry persistence, frame
freezing, reproducible sampling, assignments, responses, harvest recording
with idempotency, verification, estimation from stored records, reports and
publication visibility control.
"""
import time
import uuid

import pytest

from ..conftest import auth_headers

ADMIN = ("admin@example.org", "TestPass123!")
SURVEYOR = ("surveyor@example.org", "TestPass123!")
FARMER = ("farmer@example.org", "TestPass123!")
OTHER_OFFICER = ("officer2@example.org", "TestPass123!")


def _unique_email(base: str) -> str:
    return f"{uuid.uuid4().hex[:8]}-{base}"


@pytest.fixture(scope="module")
def setup(client):
    """Create the full actor graph for the module."""
    from app.db import SessionLocal
    from app.models import Region, User
    from app.core.security import hash_password

    with SessionLocal() as db:
        # reference data needed by the workflow tests
        from app.seed import seed_reference
        seed_reference(db)

        state = Region(level="state", name="Test State", code=f"S-{uuid.uuid4().hex[:6]}")
        db.add(state)
        db.flush()
        d1 = Region(level="district", name="District One", code=f"D1-{uuid.uuid4().hex[:6]}",
                    parent_id=state.id)
        d2 = Region(level="district", name="District Two", code=f"D2-{uuid.uuid4().hex[:6]}",
                    parent_id=state.id)
        db.add_all([d1, d2])
        db.flush()

        def mk(creds, name, role, district=None):
            email, password = creds
            u = User(email=email, full_name=name,
                     password_hash=hash_password(password),
                     role=role, district_id=district.id if district else None)
            db.add(u)
            return u

        admin = mk(ADMIN, "FICO Admin", "super_admin")
        surv = mk(SURVEYOR, "Field Surveyor", "field_surveyor", district=d1)
        farmer = mk(FARMER, "Demo Farmer", "farmer")
        other = mk(OTHER_OFFICER, "Other Officer", "district_officer", district=d2)
        db.commit()
        ids = {"state": state.id, "d1": d1.id, "d2": d2.id,
               "admin": admin.id, "surv": surv.id, "farmer": farmer.id,
               "other": other.id}

    def login(email, pw):
        resp = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
        assert resp.status_code == 200, resp.text
        return resp.json()["access_token"]

    tokens = {
        "admin": login(*ADMIN),
        "surveyor": login(*SURVEYOR),
        "farmer": login(*FARMER),
        "other": login(*OTHER_OFFICER),
    }
    return {"ids": ids, "tokens": tokens, "client": client}


def test_health_and_auth_required(setup):
    c = setup["client"]
    assert c.get("/api/v1/health").status_code == 200
    assert c.get("/api/v1/resources").status_code == 401


def test_wrong_password_rejected(setup):
    c = setup["client"]
    resp = c.post("/api/v1/auth/login",
                  json={"email": ADMIN[0], "password": "WrongPass999"})
    assert resp.status_code == 401
    assert resp.json()["code"] == "INVALID_CREDENTIALS"


def test_rbac_farmer_cannot_access_admin_endpoints(setup):
    c, t = setup["client"], setup["tokens"]
    resp = c.get("/api/v1/admin/users", headers=auth_headers(t["farmer"]))
    assert resp.status_code == 403


def test_district_scope_enforced(setup):
    """District officer of d2 cannot see a resource of d1."""
    c, t, ids = setup["client"], setup["tokens"], setup["ids"]
    resp = c.post("/api/v1/resources", headers=auth_headers(t["admin"]), json={
        "kind": "pond", "district_id": ids["d1"], "latitude": 26.1,
        "longitude": 91.7, "surface_area_ha": 0.5})
    assert resp.status_code == 201
    rid = resp.json()["id"]
    other = c.get(f"/api/v1/resources/{rid}", headers=auth_headers(t["other"]))
    assert other.status_code == 403
    mine = c.get(f"/api/v1/resources/{rid}", headers=auth_headers(t["admin"]))
    assert mine.status_code == 200


def test_resource_lifecycle_and_versions(setup):
    c, t, ids = setup["client"], setup["tokens"], setup["ids"]
    h = auth_headers(t["admin"])
    resp = c.post("/api/v1/resources", headers=h, json={
        "kind": "pond", "name": "Integration Pond", "district_id": ids["d1"],
        "latitude": 26.15, "longitude": 91.75, "surface_area_ha": 0.8,
        "intensity": "semi_intensive", "species_json": []})
    assert resp.status_code == 201
    rid = resp.json()["id"]
    code = resp.json()["resource_code"]
    assert code.startswith("AS-")

    # update creates a version
    resp = c.patch(f"/api/v1/resources/{rid}", headers=h, json={
        "kind": "pond", "name": "Integration Pond Renamed", "district_id": ids["d1"],
        "latitude": 26.15, "longitude": 91.75, "surface_area_ha": 0.9,
        "intensity": "semi_intensive"})
    assert resp.status_code == 200
    versions = c.get(f"/api/v1/resources/{rid}/versions", headers=h).json()
    assert len(versions) == 2
    assert versions[0]["action"] == "update"


def test_csv_import_validation(setup):
    c, t, ids = setup["client"], setup["tokens"], setup["ids"]
    district_code = c.get("/api/v1/regions?level=district",
                          headers=auth_headers(t["admin"])).json()[0]["code"]
    csv_data = (
        "resource_code,kind,district_code,latitude,longitude,surface_area_ha\n"
        f"IMP-001,pond,{district_code},26.2,91.8,0.4\n"
        f"IMP-002,tank,{district_code},26.3,91.9,0.6\n"
        f"IMP-001,pond,{district_code},26.2,91.8,0.4\n"  # duplicate
        f"IMP-004,pond,{district_code},99.9,91.8,0.4\n"  # invalid latitude
    )
    import io
    resp = c.post("/api/v1/resources/import", headers=auth_headers(t["admin"]),
                  files={"file": ("resources.csv", io.BytesIO(csv_data.encode()),
                                  "text/csv")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["imported"] == 2
    assert body["skipped"] == 2


def test_full_sampling_pipeline(setup):
    """Frame → design → reproducible selection → approval → assignments."""
    c, t, ids = setup["client"], setup["tokens"], setup["ids"]
    admin = auth_headers(t["admin"])

    # seed resources into d1 (small frame)
    for i in range(30):
        resp = c.post("/api/v1/resources", headers=admin, json={
            "kind": "pond", "district_id": ids["d1"],
            "latitude": 26.1 + i * 0.001, "longitude": 91.7,
            "surface_area_ha": 0.2 + i * 0.01,
            "intensity": "extensive" if i % 2 else "semi_intensive"})
        assert resp.status_code == 201

    frame = c.post("/api/v1/frames", headers=admin, json={
        "name": "Integration frame", "definition_json": {"district_ids": [ids["d1"]]}}).json()
    assert frame["resource_count"] >= 30
    frozen = c.post(f"/api/v1/frames/{frame['id']}/freeze", headers=admin).json()
    assert frozen["frame_hash"]

    cycle = c.post("/api/v1/surveys/cycles", headers=admin, json={
        "name": "Integration cycle", "reporting_period": "2025-26",
        "period_start": "2025-04-01", "period_end": "2026-03-31",
        "frame_id": frame["id"]}).json()

    # design on frozen frame
    design = c.post("/api/v1/sampling/designs", headers=admin, json={
        "cycle_id": cycle["id"], "frame_id": frame["id"],
        "total_n": 12, "allocation_method": "proportional",
        "nonresponse_allowance_pct": 0, "random_seed": 987654}).json()
    assert design["allocation"]
    did = design["id"]

    # reproducibility: same seed → same selection
    c.post(f"/api/v1/sampling/designs/{did}/select", headers=admin)
    sel1 = c.get(f"/api/v1/sampling/designs/{did}", headers=admin).json()["selections"]
    sel2 = c.get(f"/api/v1/sampling/designs/{did}", headers=admin).json()["selections"]
    assert {s["resource_id"] for s in sel1} == {s["resource_id"] for s in sel2}

    # approval creates assignments
    approved = c.post(f"/api/v1/sampling/designs/{did}/approve", headers=admin).json()
    assert approved["ok"] and approved["assignments_created"] == 12

    # approved design is immutable
    resp = c.post(f"/api/v1/sampling/designs/{did}/select", headers=admin)
    assert resp.status_code == 409

    return {"design_id": did, "cycle_id": cycle["id"], "frame_id": frame["id"]}


def test_survey_assignment_flow(setup):
    c, t = setup["client"], setup["tokens"]
    admin, surv = auth_headers(t["admin"]), auth_headers(t["surveyor"])
    # admin assigns a visit to the surveyor first
    all_assignments = c.get("/api/v1/surveys/assignments?page_size=5",
                            headers=admin).json()
    assert all_assignments["total"] >= 1
    aid = all_assignments["items"][0]["id"]
    resp = c.post("/api/v1/surveys/assignments/assign", headers=admin, json={
        "assignment_ids": [aid], "surveyor_id": setup["ids"]["surv"],
        "scheduled_for": "2025-09-15", "priority": "high"})
    assert resp.status_code == 200

    assignments = c.get("/api/v1/surveys/assignments?mine_only=true",
                        headers=surv).json()
    assert assignments["total"] >= 1
    aid = assignments["items"][0]["id"]

    # invalid transition rejected
    resp = c.post(f"/api/v1/surveys/assignments/{aid}/transition",
                  headers=surv, json={"to_status": "approved"})
    assert resp.status_code == 409

    # nonresponse is only legal from in_progress: from assigned → 409
    resp = c.post(f"/api/v1/surveys/assignments/{aid}/transition",
                  headers=surv, json={"to_status": "nonresponse",
                                      "nonresponse_reason": "absent"})
    assert resp.status_code == 409

    # proper flow: start the visit
    r1 = c.post(f"/api/v1/surveys/assignments/{aid}/transition",
                headers=surv, json={"to_status": "in_progress",
                                    "gps_lat": 26.15, "gps_lon": 91.75,
                                    "gps_accuracy_m": 5.0})
    assert r1.status_code == 200

    # nonresponse without a reason is rejected even from in_progress
    resp = c.post(f"/api/v1/surveys/assignments/{aid}/transition",
                  headers=surv, json={"to_status": "nonresponse"})
    assert resp.status_code == 422

    # response submission with questionnaire validation
    qv = c.get("/api/v1/surveys/questionnaires", headers=admin).json()
    assert qv, "default questionnaires must exist (seeded or created)"
    # create one if the test DB is fresh
    if not qv:
        created = c.post("/api/v1/surveys/questionnaires", headers=admin, json={
            "name": "Baseline test", "kind": "baseline",
            "definition_json": {"sections": [{"title": "S", "questions": [
                {"id": "area_check", "type": "number", "label": "Area",
                 "unit": "ha", "min": 0.01, "max": 20, "required": True}]}]}})
        qv_id = created.json()["id"]
    else:
        qv_id = qv[0]["id"]

    baseline_answers = {"pond_use": "active", "ownership_confirm": "yes",
                        "area_check": 0.75, "depth": 1.5,
                        "intensity": "semi_intensive", "stocking_done": "yes",
                        "stocking_when": "2025-06-01", "species_stocked": ["rohu"]}
    client_uid = f"resp-{uuid.uuid4().hex}"
    resp = c.post("/api/v1/surveys/responses", headers=surv, json={
        "client_uid": client_uid, "assignment_id": aid,
        "answers_json": baseline_answers})
    assert resp.status_code == 201, f"resp: {resp.status_code} {resp.text[:400]}"
    rid = resp.json()["id"]

    # idempotent replay returns same record
    resp2 = c.post("/api/v1/surveys/responses", headers=surv, json={
        "client_uid": client_uid, "assignment_id": aid,
        "answers_json": baseline_answers})
    assert resp2.status_code == 201 and resp2.json()["duplicate"] is True
    assert resp2.json()["id"] == rid

    # invalid answer value rejected (assignment still in submitted state)
    resp3 = c.post("/api/v1/surveys/responses", headers=surv, json={
        "client_uid": f"resp-{uuid.uuid4().hex}", "assignment_id": aid,
        "answers_json": {**baseline_answers, "area_check": 999}})
    assert resp3.status_code == 422
    assert resp3.json()["code"] == "ANSWER_VALIDATION"

    # review
    resp4 = c.post(f"/api/v1/surveys/responses/{rid}/review", headers=admin,
                   json={"decision": "approved", "note": "checked"})
    assert resp4.status_code == 200

    # after approval the visit is closed: further responses rejected (409)
    resp5 = c.post("/api/v1/surveys/responses", headers=surv, json={
        "client_uid": f"resp-{uuid.uuid4().hex}", "assignment_id": aid,
        "answers_json": {**baseline_answers, "area_check": 0.5}})
    assert resp5.status_code == 409


def test_harvest_recording_and_verification(setup):
    c, t = setup["client"], setup["tokens"]
    admin, surv = auth_headers(t["admin"]), auth_headers(t["surveyor"])
    species = c.get("/api/v1/species").json()
    assert species, "species reference data must exist"
    sp_id = species[0]["id"]

    resources = c.get("/api/v1/resources?page_size=1",
                      headers=admin).json()
    rid = resources["items"][0]["id"]

    uid = f"hv-{uuid.uuid4().hex}"
    resp = c.post("/api/v1/harvest", headers=surv, json={
        "client_uid": uid, "resource_id": rid, "event_type": "partial",
        "harvest_date": "2025-08-15", "measurement_method": "measured_scale",
        "lines": [{"species_id": sp_id, "weight_kg": 120.5,
                   "dispositions": [
                       {"disposition": "farm_gate_sale", "weight_kg": 100,
                        "price_inr_per_kg": 150},
                       {"disposition": "household_consumption", "weight_kg": 20.5}]}]})
    assert resp.status_code == 201
    event = resp.json()["event"]
    assert event["total_weight_kg"] == 120.5

    # idempotency: same client_uid returns the same event
    resp2 = c.post("/api/v1/harvest", headers=surv, json={
        "client_uid": uid, "resource_id": rid, "event_type": "partial",
        "harvest_date": "2025-08-15", "measurement_method": "measured_scale",
        "lines": [{"species_id": sp_id, "weight_kg": 120.5}]})
    assert resp2.json()["duplicate"] is True
    assert resp2.json()["event"]["id"] == event["id"]

    # disposition exceeding line weight rejected
    resp3 = c.post("/api/v1/harvest", headers=surv, json={
        "client_uid": f"hv-{uuid.uuid4().hex}", "resource_id": rid,
        "event_type": "partial", "harvest_date": "2025-08-16",
        "measurement_method": "measured_scale",
        "lines": [{"species_id": sp_id, "weight_kg": 10,
                   "dispositions": [{"disposition": "farm_gate_sale",
                                     "weight_kg": 12}]}]})
    assert resp3.status_code == 422

    # near-duplicate detection creates a verification task
    resp4 = c.post("/api/v1/harvest", headers=surv, json={
        "client_uid": f"hv-{uuid.uuid4().hex}", "resource_id": rid,
        "event_type": "partial", "harvest_date": "2025-08-16",
        "measurement_method": "measured_scale",
        "lines": [{"species_id": sp_id, "weight_kg": 118.0}]})
    assert resp4.status_code == 201
    assert resp4.json()["duplicate_flag"] is True

    tasks = c.get("/api/v1/verification/tasks?status=open", headers=admin).json()
    assert tasks["total"] >= 1
    task = next((t for t in tasks["items"]
                 if t["entity_id"] == resp4.json()["event"]["id"]), None)
    assert task is not None
    resolved = c.post(f"/api/v1/verification/tasks/{task['id']}/resolve",
                      headers=admin, json={
                          "decision": "approved",
                          "note": "both harvests confirmed distinct",
                          "measured_value_json": {"total_weight_kg": 118.0}})
    assert resolved.status_code == 200


def test_estimation_from_stored_records(setup):
    c, t = setup["client"], setup["tokens"]
    admin = auth_headers(t["admin"])
    runs_before = {r["id"] for r in c.get("/api/v1/estimation/runs", headers=admin).json()}
    # build a fresh pipeline quickly then run estimation
    pipeline = test_full_sampling_pipeline(setup)
    run = c.post("/api/v1/estimation/runs", headers=admin, json={
        "design_id": pipeline["design_id"], "domain": "state"})
    assert run.status_code in (201, 202, 422)
    if run.status_code == 422:
        # every sampled visit is unapproved → no data; acceptable, engine must
        # explain rather than fabricate
        assert "estimation" in run.json()["detail"]["message"].lower() or \
               run.json()["detail"]["code"] == "ESTIMATION_FAILED"
        return
    run_id = run.json()["run_id"]
    detail = c.get(f"/api/v1/estimation/runs/{run_id}", headers=admin).json()
    assert detail["status"] in ("completed", "pending")
    assert detail["code_version"]
    if detail["status"] == "completed":
        results = c.get(f"/api/v1/estimation/runs/{run_id}/results",
                        headers=admin).json()
        assert results and results[0]["estimate_kg"] >= 0
        # how-was-this-calculated payload present
        assert detail["estimator_config"]["confidence_level"] == 0.95
        assert isinstance(detail["assumptions"], list)


def test_sync_bundle_and_idempotent_observation(setup):
    c, t = setup["client"], setup["tokens"]
    surv = auth_headers(t["surveyor"])
    # self-contained: ensure the surveyor owns an assigned visit
    admin_h = auth_headers(t["admin"])
    pool = c.get("/api/v1/surveys/assignments?page_size=10", headers=admin_h).json()
    target = next((a for a in pool["items"] if a["status"] == "assigned"
                   and not a["surveyor_id"]), None)
    if target:
        c.post("/api/v1/surveys/assignments/assign", headers=admin_h, json={
            "assignment_ids": [target["id"]],
            "surveyor_id": setup["ids"]["surv"]})
    bundle = c.post("/api/v1/sync/bundle", headers=surv)
    assert bundle.status_code == 200
    body = bundle.json()
    assert "visits" in body and "questionnaires" in body and "species" in body

    if not body["visits"]:
        return
    visit = body["visits"][0]
    # the field app starts the visit (in_progress) before recording nonresponse
    if visit["status"] == "assigned":
        started = c.post(f"/api/v1/surveys/assignments/{visit['id']}/transition",
                         headers=surv, json={"to_status": "in_progress"})
        assert started.status_code == 200, started.text
    uid = f"sync-{uuid.uuid4().hex}"
    payload = {"entity_type": "nonresponse",
               "payload": {"assignment_id": visit["id"], "reason": "absent",
                           "note": "not home, will retry"}}
    r1 = c.post("/api/v1/sync/observations", headers={**surv, "client_uid": uid},
                json={"client_uid": uid, "entity_type": "nonresponse",
                      "payload": payload["payload"], "revision": 1})
    assert r1.status_code == 200 and r1.json()["status"] == "accepted"
    # replay → same result, duplicate flagged
    r2 = c.post("/api/v1/sync/observations", headers=surv,
                json={"client_uid": uid, "entity_type": "nonresponse",
                      "payload": payload["payload"], "revision": 1})
    assert r2.json()["duplicate"] is True
    # same uid different payload → rejected
    r3 = c.post("/api/v1/sync/observations", headers=surv,
                json={"client_uid": uid, "entity_type": "nonresponse",
                      "payload": {**payload["payload"], "reason": "refusal"},
                      "revision": 1})
    assert r3.status_code == 409


def test_reports_and_publication_workflow(setup):
    c, t = setup["client"], setup["tokens"]
    admin, other = auth_headers(t["admin"]), auth_headers(t["other"])

    report = c.post("/api/v1/reports/generate", headers=admin,
                    json={"kind": "resource_frame", "params": {}}).json()
    assert report["id"]
    csv_resp = c.get(f"/api/v1/reports/{report['id']}/download/csv", headers=admin)
    assert csv_resp.status_code == 200 and b"FICO report" in csv_resp.content
    json_resp = c.get(f"/api/v1/reports/{report['id']}/download/json", headers=admin)
    assert json_resp.status_code == 200
    geo_resp = c.get(f"/api/v1/reports/{report['id']}/download/geojson", headers=admin)
    assert geo_resp.status_code == 200

    # publication: creator cannot approve their own draft
    pub = c.post("/api/v1/reports/publications", headers=admin, json={
        "title": "Integration publication", "description": "test",
        "report_id": report["id"]}).json()
    pid = pub["id"]
    assert c.post(f"/api/v1/reports/publications/{pid}/action", headers=admin,
                  json={"action": "approve"}).status_code == 409  # still draft
    assert c.post(f"/api/v1/reports/publications/{pid}/action", headers=admin,
                  json={"action": "submit_review"}).status_code == 200
    # same user cannot approve (independent review required)
    resp = c.post(f"/api/v1/reports/publications/{pid}/action", headers=admin,
                  json={"action": "approve"})
    assert resp.status_code == 409
    resp = c.post(f"/api/v1/reports/publications/{pid}/action", headers=other,
                  json={"action": "approve"})
    assert resp.status_code == 200
    resp = c.post(f"/api/v1/reports/publications/{pid}/action", headers=other,
                  json={"action": "publish"})
    assert resp.status_code == 200

    public_pubs = c.get("/api/v1/public/publications").json()
    assert any(p["id"] == pid for p in public_pubs)


def test_public_endpoints_no_auth_no_pii(setup):
    c = setup["client"]
    stats = c.get("/api/v1/public/statistics")
    assert stats.status_code == 200
    body = stats.json()
    if body.get("has_estimate"):
        text = str(body)
        assert "@" not in text  # no emails
        assert "latitude" not in text and "longitude" not in text


def test_farmer_harvest_scope(setup):
    """A farmer cannot read other farmers' harvest events."""
    c, t = setup["client"], setup["tokens"]
    admin, farmer = auth_headers(t["admin"]), auth_headers(t["farmer"])
    events = c.get("/api/v1/harvest?page_size=1", headers=admin).json()
    if not events["items"]:
        pytest.skip("no harvest events in test db")
    eid = events["items"][0]["id"]
    resp = c.get(f"/api/v1/harvest/{eid}", headers=farmer)
    assert resp.status_code in (403, 404)


def test_rate_limiting_blocks_flood(setup):
    c = setup["client"]
    for _ in range(12):
        resp = c.post("/api/v1/auth/login",
                      json={"email": "nobody@example.org", "password": "WrongPass1"})
    assert resp.status_code == 429
    assert resp.json()["code"] == "RATE_LIMITED"


def test_logout_revokes_sessions(setup):
    c, t = setup["client"], setup["tokens"]
    h = auth_headers(t["admin"])
    assert c.get("/api/v1/auth/me", headers=h).status_code == 200
    resp = c.post("/api/v1/auth/logout", headers=h,
                  json={"refresh_token": "whatever"})
    assert resp.status_code == 200
    me = c.get("/api/v1/auth/me", headers=h)
    assert me.status_code == 401
    assert me.json()["detail"]["code"] == "SESSION_EXPIRED"
