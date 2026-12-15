# PROJECT_STATUS — FICO v1.0.0

**Status: development demonstration, implemented end-to-end.** Everything below is described
as it *is*, not as it should be. Last updated: 2026-12-15.

## 1. Implemented and verified

### Backend (`services/api`, FastAPI + SQLAlchemy)
- Authentication: login/refresh/logout, scrypt password hashing, JWT access tokens, hashed
  refresh sessions, password reset + change, account invitations with temporary passwords,
  login rate limiting (429 after window), session revocation on deactivation/logout.
- RBAC: 9 roles, state-level vs district-scoped access enforced server-side on every route;
  farmer scoping joins through `FarmerProfile.user_id`.
- Resource registry: CRUD with validation, CSV + GeoJSON import with duplicate/range checks,
  immutable version snapshots per change, archive/verify flows, frame coverage diagnostics.
- Resource frames: draft → frozen (membership hash) → used by designs.
- Sampling Studio: strata derivation, proportional & Neyman allocation, precision-target
  sample-size solver, nonresponse allowance, deterministic seeded SRSWOR selection
  (PCG64 over sorted IDs), inclusion probabilities & weights, reserve samples, rotation
  groups, design hash, approval (creates assignments), immutability after approval,
  versioned amendments, CSV/JSON export.
- Survey operations: cycles, assignment (bulk + calendar fields), status machine
  (assigned → in_progress → submitted → approved / nonresponse / cancelled) validated
  server-side, nonresponse records, reassignment with notifications, workload report.
- Questionnaires: versioned definitions with structural validation (unique ids, types, units,
  forward-only conditionals), six default instruments, preview support.
- Survey responses: server-side answer validation against the questionnaire definition,
  idempotent submission, supervisor review workflow.
- Harvest: event-level records with species lines and dispositions, disposition-sum
  validation, `client_uid` idempotency, duplicate detection (±3 days / ±15% → human review
  task), outlier flagging (kg/ha), farmer-reported flagging, correction workflow. Stocking
  transfers are stored separately and never counted as production.
- Verification centre: task inbox by kind/status, detection scan (GPS drift, stale reviews,
  random 5% selection), resolve/approve/reject/clarify/reopen with mandatory reasons,
  sample-weighing records (sample size, instrument, uncertainty) that may replace reported
  weights on explicit approval. Anomaly scores never auto-reject.
- Statistical engine: stratified SRSWOR total + FPC, Satterthwaite-t CIs, respondent-based
  nonresponse reweighting with variance inflation, singleton-stratum floor (flagged), census
  strata, all-nonresponse strata, zero-vs-missing distinction, Horvitz–Thompson,
  zero-substitution domain estimation, linearized combined ratio (kg/ha), sample-size solver,
  Monte-Carlo simulation harness.
- Estimation runs: immutable, persist estimator id/config, dataset hash, frame/design
  versions, code version, seed, assumptions, warnings, respondency diagnostics; synchronous
  for ≤400 selections, queued to the worker above that; result rows for state, district and
  species domains.
- Environment: Open-Meteo archive + NASA POWER adapters (real HTTP, caching, retries, source
  licence/resolution metadata, freshness), honest `unavailable` records for elevation,
  acquisition jobs for the worker.
- Intelligence: provider-independent assistant (Ollama / OpenAI-compatible when configured),
  deterministic statistics-backed fallback, read-only aggregate context, citations, no
  record mutation.
- Reports: 10 kinds generated live from the database as CSV/JSON/XLSX/GeoJSON/PDF;
  publication workflow draft → review → approved → published with independent-approver
  enforcement and run-reference validation; public endpoints expose approved aggregates only
  with small-cell suppression.
- Platform: in-app notifications, audit log explorer, background job monitor with retry,
  import history, system health, secure headers, correlation IDs, OpenAPI at `/docs`.

### Frontend (`apps/web`, Next.js 14 + TypeScript strict)
- 38 routes across the four workspaces; production build passes type checking.
- Design system tokens (ink/lime/mist/cobalt), Manrope/Inter/Noto Sans Bengali, tabular
  numerals, reusable states (loading/empty/error/offline), reduced-motion support.
- Command: dashboard (live metrics, CI bands, respondency), MapLibre GIS explorer with
  clustering and satellite/street basemaps (no API key needed), registry with create/import,
  resource profiles with version history, full Sampling Studio wizard, survey ops kanban,
  questionnaire builder/preview, harvest records, verification inbox with resolutions,
  analytics with "How was this calculated?", environment acquisition UI, Intelligence chat,
  reports + publication workflow, admin (users/audit/jobs/system).
- Field: mobile shell, offline bundle download, stepwise survey with autosaving drafts and
  GPS capture, outbox sync screen with per-record statuses (saved locally / uploading /
  synced / conflict / rejected) and exponential backoff, Assamese language toggle.
- Farm: five-tap harvest recording queued through the same outbox (idempotent), history with
  pending records, pond profiles, plain-language data-use explanation.
- PWA: manifest, service worker (shell caching, never caches API responses), offline page.

### Data & ML
- Deterministic synthetic dataset: 3 labelled demo districts, 1,200 resources across size /
  intensity / ownership classes, 2,552 harvest events (~1.06 t total) with realistic
  production relationships, stocking/feeding diaries, 6 published questionnaires, a frozen
  frame, an approved design (345 selections, seed 20260101), 244 approved + 36 nonresponse
  visits, 8 verification tasks, a completed estimation run.
- ML pipeline trained on synthetic data only (mean / linear / RF / LightGBM / CatBoost),
  GroupKFold farm-group leakage control, honest metrics, registry rows flagged
  `is_synthetic=True, active=False`.

## 2. Recorded test results (actual, 2026-12-15)

- `pytest services/api/tests tests/statistical` → **51 passed** (32 unit, 16 integration,
  3 statistical) in ~2 s.
- Statistical simulation (300 runs, sample fraction 0.10, seed 20260101) on synthetic
  populations with known totals:
  - Bias: **−214 kg (−0.02% relative)** — estimator behaves as design-unbiased.
  - RMSE: 66,734 kg; mean variance estimate tracks the true sampling variance
    (ratio **1.027**).
  - CI coverage: **92.7%** at nominal 95% (300 runs). Honest interpretation: within sampling
    noise of nominal but not "demonstrated 95%"; the t-based interval with the nonresponse
    inflation is slightly conservative-friendly, and coverage varies by seed. Not claimed as
    proof of nominal coverage.
  - 25% nonresponse raises RMSE from ≈66.7 t to ≈82.3 t — uncertainty increase is visible
    and quantified rather than hidden.

## 3. Partially implemented

- Questionnaire builder UI supports structure preview and basic question scaffolding; a full
  drag-and-drop editor and per-question multilingual editing remain backlog.
- Sample weighing UI exists in the verification panel; full instrument-calibration audit
  trails are not implemented.
- Rotation groups are assigned and stored; rotation-specific covariance handling for
  between-cycle change estimation is documented as future work (see methodology).
- District boundaries in the GIS explorer are synthetic fixtures via the import mechanism;
  no official Assam boundary dataset is bundled (licensing must be checked first).
- Playwright e2e specs are provided (`tests/e2e/fico.spec.ts`) but are not executed in CI
  sandbox runs (browser download constrained); they must be run locally per README.

## 4. Requires external credentials / department access

- Email/SMS delivery for password resets and notifications (adapters not configured; the
  reset flow surfaces tokens via notifications in demo mode only).
- S3/MinIO object storage for evidence (works locally on the filesystem store).
- Sentinel-2 / Sentinel-1 and JRC Global Surface Water raster pipelines (source registered,
  acquisition not implemented — licence verification required first).
- Ollama or an OpenAI-compatible LLM for generative Intelligence answers (deterministic
  fallback covers everything without a key).
- Real departmental datasets, pilot district selection and official sign-off.

## 5. Known bugs / limitations

- `@app.on_event("startup")` deprecation warnings (works; migrate to lifespan eventually).
- Datetime `utcnow()` deprecation warnings in `report_service.py` and models defaults.
- SQLite lacks true concurrency; production deployments must use the Postgres compose path.
- The frontend login stores tokens in localStorage — acceptable for the demonstration; a
  hardened deployment should move to httpOnly cookies with CSRF protection (documented in
  `docs/security/security-notes.md`).
- Public statistics suppress domains < 1,000 kg, but no advanced disclosure control (e.g.
  complementary suppression across districts) is implemented.
- Chart tooltips are mouse-first; keyboard table equivalents are provided (accessibility note
  in the public statement).
- GPS-capture in the browser requires secure context (localhost/HTTPS); the survey form
  degrades gracefully without it.

## 6. Explicitly NOT done (and not claimed)

- No trained-on-real-data ML models; no claim of model validation.
- No government endorsement, GIGW certification, DPDP compliance assessment or security
  certification of any kind.
- No official boundaries or real farmer data anywhere in the shipped datasets.
