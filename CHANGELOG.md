# Changelog

## 1.0.0 — 2026-12-15

First complete engineering demonstration of FICO (challenge NESFIC-D-32).

### Added
- FastAPI backend: 17 router modules (auth, resources, frames, sampling, surveys, harvest,
  verification, estimation, environment, intelligence, reports, notifications, sync, admin,
  public, evidence, meta) with SQLAlchemy 2 models covering ~40 entities.
- Statistical engine: stratified SRSWOR with FPC, Satterthwaite-t CIs, respondent-based
  nonresponse reweighting, singleton floor, domain estimation, linearized ratio, HT,
  sample-size solver, Monte-Carlo harness.
- Sampling engine: deterministic seeded SRSWOR, proportional/Neyman allocation, precision
  targets, nonresponse allowance, reserve samples, rotation groups, design hashing.
- Offline sync: bundle download, IndexedDB outbox, idempotency ledger, conflict semantics,
  retry with backoff.
- Verification centre with detection scans, human-only resolutions and sample weighing.
- Environmental adapters (Open-Meteo, NASA POWER) with caching, retries, provenance.
- Reports (CSV/JSON/XLSX/GeoJSON/PDF) and the publication approval workflow.
- Next.js frontend with FICO Command, FICO Field (offline-first), FICO Farm, FICO Public;
  design system, PWA shell, Assamese support, MapLibre GIS, Recharts analytics.
- ML pipeline (synthetic-only, leakage-controlled evaluation, model registry flags).
- Deterministic synthetic dataset + one-click seed (`python -m app.seed`).
- 51 backend tests (unit/integration/statistical simulations), 32 rendered architecture
  diagrams, full documentation suite, Docker Compose deployment, CI workflow.

### Known issues at release
See `PROJECT_STATUS.md` §5 (deprecation warnings, SQLite concurrency limits, localStorage
tokens in demo mode, chart tooltips mouse-first).
