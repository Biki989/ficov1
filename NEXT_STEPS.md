# NEXT_STEPS — prioritised backlog

Ordered by (impact × readiness ÷ risk). Items marked **[demo-safe]** can be done without any
external access; items needing credentials or department data are grouped at the end.

## P0 — correctness and hardening before any real pilot

1. **Move API auth to httpOnly cookies + CSRF** for the web app while keeping Bearer tokens
   for the PWA offline path. [demo-safe]
2. **Alembic baseline migration** — generate the initial autogenerate migration and make
   `alembic upgrade head` the only table-creation path in production; keep
   `auto_create_tables` for dev only. [demo-safe]
3. **Complementary suppression** for public statistics (a district must not be recoverable
   from state-minus-others). [demo-safe]
4. **Disclosure-safe public map**: aggregate grid view (heat counts) instead of any point
   rendering for public consumption. [demo-safe]
5. **Backups**: scheduled `pg_dump` + evidence-store sync with restore drills (script exists
   in `infra/scripts/`; wire into compose + CI). [demo-safe]
6. **Playwright CI run** — execute `tests/e2e/fico.spec.ts` against the compose stack in CI
   with browser binaries cached. [demo-safe]

## P1 — scientific completion

7. **Rotation covariance**: implement change-over-time estimation with the documented
   rotation method, or explicitly restrict releases to level estimates per cycle. [demo-safe]
8. **Neyman allocation UX**: variance-hint collection from previous cycles inside the
   Sampling Studio (engine support already exists). [demo-safe]
9. **Temporal estimation for partial diaries**: an approved method for annualising partial
   harvest observations (mandate forbids interpreting incomplete diaries as annual totals —
   build the explicit method, then enable it). [demo-safe]
10. **Species multilingual names in UI tables** — the data model already carries Assamese
    names; surface them in Command tables. [demo-safe]
11. **Model-assisted estimator gate**: implement the difference estimator behind a validation
    flag; only enable after comparing against the design-based baseline on simulation data
    with recorded results. [demo-safe]

## P2 — field experience

12. **Visit rescheduling UI** and calendar view in Command (data fields already exist).
13. **Voice input** for numeric questions in Field with manual fallback (Web Speech API,
    progressive enhancement). [demo-safe]
14. **Photo compression** before queueing (canvas downscale to ≤1280px, quality 0.8) to cut
    sync payload sizes on 2G connections. [demo-safe]
15. **Conflict resolution UI** in Field (currently server-assisted; give surveyors a
    side-by-side chooser). [demo-safe]
16. **Background sync registration** where supported, with the manual/reconnect path as the
    guaranteed default. [demo-safe]

## P3 — platform growth

17. **Redis-backed rate limiting and caching** shared across replicas (compose already
    provides Redis; the in-DB limiter is single-instance).
18. **MinIO evidence storage adapter** (S3-compatible) behind the existing filesystem seam.
19. **Email/SMS notification adapters** (SMTP + a gateway) behind feature flags.
20. **OpenAPI-generated TypeScript contracts** in `packages/contracts` to replace hand-written
    API types.
21. **District-officer UI for the frame**: coverage dashboards exist; add block/village drill
    down and gap maps.

## Needs credentials or department action

22. Sentinel-2/1 + JRC Global Surface Water acquisition pipeline (licence verification first).
23. Elevation from Copernicus DEM / SRTM.
24. Official Assam administrative boundaries from a licensed source, imported via the GeoJSON
    mechanism (replacing synthetic fixtures).
25. Real demonstration on department data with a scientific review board; pilot district
    selection and questionnaire approval.
26. GIGW accessibility audit and DPDP compliance assessment (statements in the app currently
    describe engineering practice, not certification).
27. Production hosting: TLS termination, secrets management, monitoring/alerting, log retention.

## Build-order suggestion for a new agent

1. P0 items 2, 3, 5, 6 (foundation correctness).
2. P1 items 7–9 (scientific completion, in order).
3. P2 items 14–15 (visible field wins).
4. Everything else opportunistically; keep `PROJECT_STATUS.md` truthful after each merge.
