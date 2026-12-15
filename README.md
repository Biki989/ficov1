# FICO — Fisheries Intelligence Platform

**Better data. Better fisheries.**

FICO is a production-oriented web application for the **Scientific Sample Survey for Pond and
Tank Aquaculture Production Estimation** (challenge NESFIC-D-32, Assam, India). It estimates
fish production from a probability sample of ponds and tanks — with reproducible sampling,
offline-capable field surveys, human-reviewed data quality and design-based statistical
estimates with quantified uncertainty.

> **This repository ships a development demonstration.** All demonstration data is synthetic
> and clearly labelled. It is not official statistics of the Government of Assam and implies no
> departmental endorsement, certification or readiness for statewide deployment.

---

## What is implemented (see `PROJECT_STATUS.md` for the honest list)

| Workspace | Purpose | Highlights |
| --- | --- | --- |
| **FICO Command** | Government portal | Live dashboard, MapLibre GIS explorer, resource registry with versioning, 10-step Sampling Studio, survey operations kanban, questionnaire builder, harvest records, verification centre, production analytics with "How was this calculated?", environment intelligence, read-only AI assistant, reports & publication workflow, administration |
| **FICO Field** | Mobile-first surveys | Offline bundle, stepwise questionnaire with autosaving drafts, GPS capture, IndexedDB outbox with idempotency keys, sync status, English/Assamese |
| **FICO Farm** | Farmer diary | Five-tap harvest recording, personal summaries, plain-language data explanations, offline recording |
| **FICO Public** | Open statistics | Landing, methodology, published aggregate statistics with small-cell suppression, publications list, privacy & accessibility statements |

## Architecture in 30 seconds

```
apps/web          Next.js 14 (App Router, TypeScript strict, Tailwind, MapLibre, Recharts,
                  TanStack Query, Dexie offline outbox, PWA service worker)
services/api      FastAPI modular monolith — 17 routers, SQLAlchemy 2 models, JWT+scrypt auth,
                  role/district RBAC, audit trail, idempotent sync endpoints
services/worker   Background jobs (estimation, environment acquisition) with retry/backoff
services/ml       Synthetic-only ML pipeline (mean/linear/RF/LightGBM/CatBoost), leakage-
                  controlled GroupKFold evaluation, model registry (flagged synthetic)
engines           Pure Python statistical engine (stratified SRSWOR + FPC, domains,
                  linearized ratio, Monte-Carlo harness) and sampling engine (seeded PCG64
                  SRSWOR, proportional/Neyman allocation, reserve samples, rotation groups)
data/synthetic    Deterministic seed: 3 districts, 1,200 resources, 2,500+ harvest events,
                  a complete sampling cycle and a computed estimation run
docs              Architecture decisions, diagrams (32 rendered Mermaid), methodology, API map
```

## Quick start (local, no paid services)

Prerequisites: **Python 3.12**, **Node 18+**, and either Docker (for the full stack) or nothing
at all — SQLite keeps the default dev setup dependency-free.

### Option A — SQLite dev mode (fastest)

```bash
# 1. Backend
cd services/api
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed                 # creates fico.db + full synthetic demo dataset
uvicorn app.main:app --port 8000   # API on http://localhost:8000 (docs at /docs)

# 2. Frontend (second terminal)
cd apps/web
npm install
npm run dev                        # http://localhost:3000

# 3. Optional background worker (third terminal)
cd services/worker
python worker.py
```

### Option B — Docker Compose (PostgreSQL + Redis + MinIO)

```bash
docker compose up --build
# API on :8000, web on :3000, Postgres :5432, Redis :6379, MinIO :9000
docker compose exec api python -m app.seed
```

Windows PowerShell equivalent (Option A):

```powershell
cd services\api
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --port 8000
```

### Demonstration accounts (development only)

Password for all demo accounts: **`FicoDemo2026!`**

| Role | Email |
| --- | --- |
| Super administrator | `admin@fico.demo` |
| State administrator | `state@fico.demo` |
| District officer (Kamrup) | `dofficer.kamrup@fico.demo` |
| Field surveyor | `surveyor1@fico.demo` … `surveyor6@fico.demo` |
| Verification officer | `verifier@fico.demo` |
| Statistician | `statistician@fico.demo` |
| Researcher | `researcher@fico.demo` |
| Farmer | `farmer@fico.demo` |

Demo accounts exist **only** when `FICO_DEMO_MODE=true`; the seeder refuses to run in
production (`FICO_DEMO_GUARD=true` refuses `environment=production`).

## Common commands

```bash
# tests (backend: 51 unit/integration/simulation tests)
cd services/api && python -m pytest tests -q
cd .. && python -m pytest ../tests/statistical -q   # from services/worker? see tests/statistical

# ML pipeline (synthetic, labelled)
cd services/ml && python ml_pipeline.py

# regenerate demonstration data from scratch
cd services/api && python -m app.seed

# database backup / restore (Postgres deployment)
bash infra/scripts/backup.sh
bash infra/scripts/restore.sh dump.sql

# render the 32 architecture diagrams (needs @mermaid-js/mermaid-cli)
cd docs/diagrams/src && for f in *.mmd; do mmdc -i "$f" -o "../$(basename ${f%.mmd}).svg"; done
```

## Documentation map

| Document | Contents |
| --- | --- |
| `AGENTS.md` | How an AI coding agent should work in this repository safely |
| `PROJECT_STATUS.md` | Implemented / partial / external-credential features, test status, known bugs |
| `NEXT_STEPS.md` | Prioritised backlog for continuing development |
| `ARCHITECTURE_DECISIONS.md` | Decision log with trade-offs |
| `docs/scientific-methodology/estimation.md` | Estimator, variance, nonresponse handling, simulation results |
| `docs/architecture/system-overview.md` | Component walkthrough |
| `docs/security/security-notes.md` | Controls, unresolved findings, compliance boundaries |
| `docs/api/endpoints.md` | Endpoint map + link to live OpenAPI at `/docs` |
| `docs/diagrams/` | 32 rendered diagrams + editable Mermaid sources |

## The scientific core, briefly

Total production is estimated with the stratified SRSWOR estimator
`Ŷ = Σ N_h · ȳ_h` and variance `V̂ = Σ N_h²(1 − n_h/N_h) s²_h / n_h`, with the finite
population correction, Satterthwaite-t confidence intervals, documented respondent-based
nonresponse reweighting, zero-vs-missing distinction, domain (district/species) estimation and
a linearized combined ratio estimator for productivity per hectare. A Monte-Carlo harness
evaluates bias/RMSE/coverage on synthetic populations with known totals. Details and recorded
simulation results: `docs/scientific-methodology/estimation.md`.

## License

MIT — see `LICENSE`. The name FICO and the design blueprint belong to this project's
challenge submission context.
