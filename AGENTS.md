# AGENTS.md — working in this repository with an AI coding agent

Welcome, agent. This file tells you what FICO is, how it is built, and the rules that keep
you from breaking the scientific guarantees while you change things. You do **not** need the
original challenge conversation to work here — everything important is documented in this repo.

## 1. What FICO is

FICO estimates pond-and-tank aquaculture production for Assam (challenge NESFIC-D-32) using
**probability sampling** instead of full enumeration. Four workspaces share one API and
database: FICO Command (government), FICO Field (offline-first surveyors), FICO Farm
(farmers), FICO Public (aggregate statistics).

## 2. Repository layout

| Path | Responsibility |
| --- | --- |
| `apps/web` | Next.js 14 App Router frontend. Pages live in `app/`, features in `features/`, shared UI in `components/ui.tsx`, state in `lib/` (auth, api, offline, i18n, format). |
| `services/api/app` | FastAPI app. `routers/` (HTTP), `engines/` (pure statistics/sampling), `services/` (estimation service, report generator, environment adapters), `models.py` (all tables), `seed.py` (demo data), `core/` (auth, RBAC, errors, audit, rate limit). |
| `services/worker` | Job loop over the `background_jobs` table (estimation, environment, reports). |
| `services/ml` | Synthetic-only ML pipeline and model registry writer. |
| `data/synthetic` | Thin CLI wrapper around `app.seed` (documented demo dataset). |
| `docs/` | Architecture, diagrams (`docs/diagrams/src/*.mmd` + rendered SVG), methodology, API map, security notes. |
| `tests/` | `services/api/tests` (pytest unit+integration) and `tests/statistical` (Monte-Carlo). |
| `infra/` | Dockerfiles, scripts (backup/restore/dev), `.env.example` at repo root. |

## 3. Setup & test commands

```bash
# backend
cd services/api
pip install -r requirements.txt
python -m app.seed          # fresh demo DB (drops and recreates tables!)
uvicorn app.main:app --port 8000

# tests — MUST pass before you commit anything
python -m pytest tests -q                 # 32 unit + 19 integration
cd ../../ && python -m pytest tests/statistical -q   # simulations (marked slow)

# frontend
cd apps/web && npm install && npm run build   # typecheck+build must be green
npm run dev

# ML (synthetic only)
cd services/ml && python ml_pipeline.py
```

The default database is `services/api/fico.db` (SQLite) via `FICO_DATABASE_URL`. Tests use a
fresh temp database automatically (see `services/api/tests/conftest.py`).

## 4. Coding conventions

- Backend: Python 3.12, SQLAlchemy 2.0 typed mappings, Pydantic v2 request models, routers
  thin and services fat. Errors use `AppError(code, message, status)` → envelope
  `{code, message, correlation_id, field_errors}`. Never return raw exceptions.
- Frontend: TypeScript strict. One feature per directory under `features/`, thin route files
  under `app/`. Data fetching via TanStack Query. Design tokens in `tailwind.config.ts`
  (ink `#102D27`, lime `#C9F45D`, mist `#F2F5F3`, cobalt `#3267E3`) — do not invent new
  accent colours.
- Every user-visible statistic is computed from the database. No hardcoded analytics numbers.

## 5. Database rules

1. All changes to models go through `models.py` and an Alembic migration
   (`alembic revision --autogenerate` from `services/api`). `auto_create_tables` is a dev
   convenience only.
2. Geometry is stored as `latitude/longitude` floats + GeoJSON in JSON columns (works on both
   SQLite and Postgres). Do not introduce PostGIS-only columns without a migration and a
   documented fallback.
3. Weights are canonical **kilograms**, areas **hectares**, UTC timestamps everywhere.
4. Consequential resource changes must append a `resource_versions` snapshot (see
   `routers/resources.py::_create_version`).
5. Never delete production records silently — archive resources; harvest corrections go through
   verification with revision numbers.

## 6. Security invariants (never break these)

- Server-side RBAC on every route (`require_roles`, `require_district_access`). Frontend guards
  are convenience only.
- Farmer data is scoped through `FarmerProfile.user_id`, **not** `user.id` equality on
  `resources.farmer_id`.
- `client_uid` idempotency on all submissions (harvest, responses, sync). A replayed UID with a
  different payload is a 409, not an update.
- Evidence uploads: mimetype + size whitelist, checksum, non-public storage.
- Passwords: scrypt via `core/security.py`; never log or return tokens/hashes; audit entries
  contain ids and actions, never secrets.
- CORS is a comma-separated allowlist (`FICO_CORS_ORIGINS`); keep it restrictive in production.
- Demo seeding must be impossible in production (`FICO_DEMO_GUARD`).

## 7. Statistical invariants (the reason this app exists)

The engine in `services/api/app/engines/statistics.py` is the contract:

1. Selection must be **deterministic**: sorted IDs + `numpy.random.PCG64(seed)`. Same frame +
   allocation + seed ⇒ identical sample, forever.
2. Inclusion probability π = n_h/N_h, weight = N_h/n_h. Never estimate with unrecorded weights.
3. A non-census stratum with one respondent must never report zero variance — either raise
   (`singleton_floor=False`) or apply the flagged pooled-variance floor.
4. Zero production ≠ missing production. Approved visit with no harvest = 0.0; no approved
   visit = `None` (nonresponse handled by the documented reweighting).
5. Estimation runs are immutable and persist estimator id, config, dataset hash, frame/design
   versions, code version, seed, assumptions, warnings.
6. Approved sampling designs are immutable. Amendments create a superseding version.
7. Model/ML output is never shown or published as a statistical estimate; the model-assisted
   path stays off unless a validated improvement is recorded.
8. Any change to engine formulas requires updated unit tests AND a re-run of
   `tests/statistical` with results recorded honestly in `PROJECT_STATUS.md`.

## 8. UI/UX rules

- Respect the design language: generous whitespace, editorial headings (Manrope), Inter body,
  tabular numerals for statistics, minimal borders, no purple gradients, no glassmorphism.
- Every major screen needs loading, empty, error and offline states (`components/ui.tsx`
  provides `Loading`, `EmptyState`, `ErrorState`, `Note`).
- Mobile: 44px touch targets, bottom navigation, responsive from 320px. Public pages must not
  horizontally scroll at 375px.
- Assamese support uses Noto Sans Bengali (`font-assamese`); never fake it with a fallback font.
- `prefers-reduced-motion` is honoured globally in `globals.css` — keep it that way.

## 9. How to modify safely (checklist)

1. Read the relevant section of `ARCHITECTURE_DECISIONS.md` first — there may be a recorded
   reason a thing looks odd.
2. Change models → migration → code → tests in that order.
3. Run the full backend test suite and the frontend build. Both must pass.
4. If you touched the statistical or sampling engine, re-run the simulations and update
   `PROJECT_STATUS.md` (§ Recorded simulation results) with the actual numbers.
5. If you add a page, add its loading/empty/error states and register it in the shell
   navigation only where the roles allow it.
6. Update `PROJECT_STATUS.md` and `CHANGELOG.md` — future agents rely on the status being true.
7. Regenerate diagrams if you change architecture (sources in `docs/diagrams/src`, render with
   `mmdc`).

## 10. Known traps (learned the hard way)

- SQLite has `autoflush=False` in this repo — duplicate checks inside import loops must check
  a local set of pending codes, not just the DB (see the CSV import fix).
- `Session.get()` misses pending inserts; `db.flush()` before uniqueness-dependent logic in
  bulk seeding.
- The farmer scope check must join through `FarmerProfile.user_id` (two places fixed this).
- FastAPI returns of `(body, status_code)` tuples are wrong — use `JSONResponse(status_code=…)`.
- The `@app.on_event("startup")` hook is deprecated; keep it until you deliberately migrate to
  lifespan handlers.
- `mmdc` has no `activityDiagram` support and sequence `Note` text may not contain semicolons.

## 11. Things that stay out of scope

No real government datasets, no official statistics, no legal-compliance claims (DPDP/GIGW
need formal assessment), no trained-on-real-data models, no paid-service dependencies. When a
capability needs credentials (SMS, email, S3), implement the adapter seam and leave the
integration disabled by default — like `environment_adapters.py` does.
