# Integration & statistical tests

- Backend integration tests live in `services/api/tests/` (pytest): auth, RBAC, registry,
  frames, sampling reproducibility, survey transitions, harvest idempotency, verification,
  sync conflicts, estimation, reports/publications, rate limiting.
- Statistical simulations live in `../statistical/` (bias, RMSE, variance ratio, CI coverage,
  nonresponse sensitivity, reproducibility).
- Browser end-to-end specs live in `../e2e/` (Playwright): admin/surveyor/farmer journeys,
  offline draft persistence, mobile overflow check, unauthorised access probes.

Run everything:  python -m pytest services/api/tests tests/statistical -q
