# System overview

FICO is a modular monolith with a Next.js PWA. The FastAPI service exposes ~90 endpoints
under `/api/v1` (live OpenAPI at `/docs`); a worker executes long jobs from a shared table;
the frontend is one Next.js app serving four role-scoped workspaces.

## Components

```
apps/web          Next.js 14 (App Router). Four route groups:
                  (public)/, command/, field/, farm/.
                  lib/api.ts (fetch + error envelopes), lib/auth.tsx (JWT, role redirects),
                  lib/offline.ts (Dexie outbox, bundle, sync), lib/i18n.tsx (en/as).
services/api/app  main.py assembles 17 routers; config.py (env); db.py (engine/session);
                  models.py (~40 tables); core/ (security, deps, errors, audit, ratelimit);
                  engines/ (statistics.py, sampling.py — pure, dependency-light);
                  services/ (estimation_service.py, report_service.py, environment_adapters.py);
                  seed.py (deterministic demo dataset).
services/worker   Polls background_jobs; executes estimation/environment/report jobs with
                  attempts + exponential backoff.
services/ml       Synthetic training pipeline; writes model_versions registry rows.
```

## Data flow (happy path)

1. **Registry** — officers import/register ponds; every consequential change snapshots a
   `resource_versions` row.
2. **Frame** — eligibility filters produce a `resource_frames` + `frame_memberships` set;
   freezing hashes the membership list.
3. **Design** — Sampling Studio derives strata (district × intensity), resolves allocation,
   draws the sample with a persisted seed, stores π/weights, and on approval materialises
   `survey_assignments`.
4. **Field** — surveyors download their bundle (visits + questionnaires + species) into
   IndexedDB, conduct stepwise surveys offline, and submit through the outbox; the server's
   idempotency ledger makes replays safe.
5. **Harvest** — farmers and surveyors record events (species lines + dispositions) with the
   same idempotency guarantees; detectors open verification tasks instead of auto-editing.
6. **Verification** — reviewers compare evidence, may record measured values (sample
   weighing), approve/reject with reasons; everything audited.
7. **Estimation** — an approved design + its observations feed the pure statistical engine;
   results (state/district/species/productivity) persist as immutable runs with assumptions
   and warnings.
8. **Publication** — reports generated from live state move draft → review → approved →
   published; the public endpoints expose only approved aggregates with suppression.

## Key invariants (enforced in code, tested)

- Same frame + allocation + seed ⇒ identical sample.
- Zero ≠ missing production.
- Anomaly scores never auto-reject records.
- Approved designs/publications are immutable; amendments supersede.
- Assistant/intelligence is read-only over aggregates.

See `docs/diagrams/` for the 32 rendered architecture diagrams (context, DFDs, UML, ERD,
sequences, state machines, pipelines, trust boundaries) with editable Mermaid sources in
`docs/diagrams/src/`.
