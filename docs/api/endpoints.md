# API endpoint map (implemented)

All routes are prefixed `/api/v1`, return JSON envelopes, and use bearer auth except where
noted. Live interactive docs: **http://localhost:8000/docs** (OpenAPI). Errors use
`{code, message, correlation_id, field_errors}`.

## Meta (public)
- `GET /health` — liveness + version
- `GET /regions?level=` — administrative regions (synthetic fixtures flagged)
- `GET /species` — species reference (English/Assamese/scientific names)
- `GET /public/statistics` — approved aggregates with small-cell suppression (no auth)
- `GET /public/publications` — published documents only (no auth)

## Auth (`/auth`)
- `POST /login` · `POST /refresh` · `POST /logout` · `GET /me`
- `POST /password-reset/request` · `POST /password-reset/confirm`
- `POST /change-password`

## Resources (`/resources`)
- `GET /` (search/filter/paginate, district-scoped) · `POST /` · `GET /{id}` (profile +
  versions + survey history) · `PATCH /{id}` · `POST /{id}/archive` · `POST /{id}/verify`
- `GET /{id}/versions`
- `POST /import` (CSV, validated, duplicate-skipped) · `POST /import-geojson` (Polygon
  features)
- `GET /coverage/report` — frame coverage diagnostics

## Frames (`/frames`)
- `GET /` · `POST /` · `GET /{id}` (strata breakdown) · `POST /{id}/freeze`

## Sampling (`/sampling`)
- `GET /designs` · `POST /designs` (wizard: allocation resolve + draft strata)
- `GET /designs/{id}` (strata + selections with π/weights)
- `POST /designs/{id}/select` (deterministic draw; refused on approved designs)
- `POST /designs/{id}/approve` (creates assignments)
- `POST /designs/{id}/amend` (versioned supersede)
- `GET /designs/{id}/export?format=csv|json`

## Surveys (`/surveys`)
- `POST /cycles` · `GET /cycles` · `POST /cycles/{id}/activate`
- `GET /assignments` (filters: status/cycle/surveyor/district/mine_only)
- `POST /assignments/assign` (bulk surveyor assignment + notifications)
- `POST /assignments/{id}/transition` (validated state machine; nonresponse requires reason)
- `POST /assignments/{id}/reassign`
- `GET /workload`
- `GET /questionnaires` · `GET /questionnaires/{id}` · `POST /questionnaires/validate` ·
  `POST /questionnaires`
- `POST /responses` (validated against questionnaire; idempotent by client_uid)
- `POST /responses/{id}/review`

## Harvest (`/harvest`)
- `POST /` (event + species lines + dispositions; idempotent; duplicate/outlier detection)
- `GET /` (filters: resource/district/species/date range; farmer-scoped)
- `GET /{id}` · `POST /{id}/correction-request`

## Verification (`/verification`)
- `GET /tasks` · `POST /tasks/generate` (detection scan)
- `POST /tasks/{id}/resolve` (approve/reject/clarify/reopen with reason)
- `POST /sample-weighing` (measured sample + instrument + uncertainty)

## Estimation (`/estimation`)
- `POST /runs` (≤400 selections synchronous 201, larger queued 202)
- `GET /runs` · `GET /runs/{id}` (full methodology payload) · `GET /runs/{id}/results`
- `GET /dashboard` (latest completed run + operational metrics)

## Environment (`/environment`)
- `GET /sources` (licence/resolution metadata)
- `POST /resources/{id}/acquire` (`?immediate=false` queues a job)
- `GET /resources/{id}/observations` (with freshness per variable)

## Intelligence (`/intelligence`)
- `GET /status` · `POST /query` (read-only; deterministic fallback without an LLM)

## Reports (`/reports`)
- `GET /kinds` · `GET /` · `POST /generate` · `GET /{id}/download/{csv|json|xlsx|geojson|pdf}`
- `GET /publications` · `POST /publications` · `POST /publications/{id}/action`
  (submit_review / approve / publish / withdraw with independent-approver enforcement)

## Sync (`/sync`)
- `POST /bundle` (offline visits + questionnaires + species)
- `POST /observations` (idempotency ledger; 409 PAYLOAD_MISMATCH on UID reuse with different
  payload; entity types: survey_response, harvest_event, nonresponse, stocking, feeding)
- `POST /resolve-conflict`

## Platform
- `GET|POST /notifications` (list/mark read)
- `GET /evidence` upload `POST /evidence` (typed, size-capped, checksummed), `GET /evidence/{id}`
- `GET /admin/users` · `POST /admin/users` · `PATCH /admin/users/{id}` · `GET /admin/audit-logs`
  · `GET /admin/system` · `GET /admin/jobs` · `POST /admin/jobs/{id}/retry`

## Role matrix (abbreviated)

| Endpoint family | Roles |
| --- | --- |
| frames/sampling design | super_admin, state_admin, statistician |
| design approval | super_admin, state_admin |
| resources write | + district_officer, field_surveyor |
| survey assignment ops | super_admin, state_admin, district_officer, statistician |
| visits (own) | field_surveyor, verification_officer, district_officer |
| harvest farmer write | farmer (own resources), surveyors/officers (scoped) |
| verification review | super_admin, state_admin, verification_officer, district_officer |
| estimation run | super_admin, state_admin, statistician |
| reports/publications | + district_officer |
| admin | super_admin, state_admin (district_officer sees own-district users) |
