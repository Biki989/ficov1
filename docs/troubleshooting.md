# Troubleshooting guide

## Docker / ports

| Symptom | Fix |
| --- | --- |
| `bind: address already in use` on 3000/8000 | stop the conflicting process: `lsof -i :3000` (macOS/Linux) or `netstat -ano \| findstr :3000` (Windows), then retry |
| compose build fails on npm step | ensure Docker Desktop has ≥4 GB RAM; retry `docker compose build web` |
| worker container exits immediately | it shares the API image; check `docker compose logs worker` — usually the DB URL env var |

## Database / migrations

| Symptom | Fix |
| --- | --- |
| `alembic upgrade head` says "Can't locate revision" | the `alembic_version` table belongs to another DB; point `FICO_DATABASE_URL` at the intended database and re-run |
| SQLite `database is locked` | SQLite allows one writer; use the Postgres compose deployment for concurrent access |
| `no such table` at startup in dev | dev auto-creates tables; if `FICO_AUTO_CREATE_TABLES=0`, run `alembic upgrade head` first |
| Demo data missing | `python -m app.seed` (from `services/api`); it **drops and recreates** everything |
| Reset demo data | `bash infra/scripts/dev.sh reset` (or `.\infra\scripts\dev.ps1 reset`) |

## Environment variables

| Symptom | Fix |
| --- | --- |
| Frontend calls `http://localhost:8000` from a phone | set `NEXT_PUBLIC_API_URL` to a LAN-reachable URL and rebuild the web image |
| CORS errors in the browser console | add the exact frontend origin to `FICO_CORS_ORIGINS` (comma-separated, no trailing slash) |
| `JWT_SECRET` changed and everyone is logged out | expected — tokens are signed with it |
| Demo login fails | confirm `FICO_DEMO_MODE=true` and the seed ran; password is `FicoDemo2026!` |

## Frontend ↔ backend connectivity

1. API healthy? `curl http://localhost:8000/api/v1/health`
2. Public stats reachable without auth? `curl http://localhost:8000/api/v1/public/statistics`
3. Login via curl:
   `curl -X POST http://localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' -d '{"email":"admin@fico.demo","password":"FicoDemo2026!"}'`
4. If the UI shows the dashboard skeleton forever, check the browser console for the
   `ApiError` code — `NO_AUTH`/`SESSION_EXPIRED` means the token expired; sign in again.
5. Field app offline: records are queued in IndexedDB; use the Sync tab and "Send pending
   records now" after connectivity returns.

## Statistical sanity

- If the dashboard shows "No completed estimation run yet", approve a design and execute a
  run (Sampling Studio → Approve; Analytics → Re-run estimation).
- `ESTIMATION_FAILED: design must be approved before estimation` — the design is still draft.
- `ESTIMATION_FAILED: design has no drawn sample` — press "Draw the random sample" first.
