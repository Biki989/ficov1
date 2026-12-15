# Security notes (engineering practice, not certification)

## Implemented controls

| Control | Implementation |
| --- | --- |
| Password storage | scrypt (n=16384, r=8, p=1) with per-password salt; constant-time comparison |
| Sessions | JWT access (60 min) + rotating refresh tokens stored as SHA-256 hashes; sessions revoked on logout/deactivation/password change; inactivity window enforced server-side |
| RBAC | Server-side role checks + district scoping on every route; farmers scoped through `FarmerProfile.user_id`; 403/404 semantics avoid existence disclosure |
| Rate limiting | Login attempts counted per identifier/IP over a sliding window → 429 |
| Validation | Pydantic schemas on all inputs; questionnaire answer validation server-side; disposition sums cannot exceed line weights |
| Idempotency | `client_uid` ledger (`sync_events`) with payload hashing; replay-safe submissions |
| Uploads | MIME whitelist (JPEG/PNG/WebP), size cap (10 MB, config), SHA-256 checksum, non-public storage, authorised download route only |
| Headers | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; HSTS + CSP `default-src 'self'` in production |
| CORS | Explicit allowlist via `FICO_CORS_ORIGINS` |
| Audit | Actor, role, action, entity, detail, IP, timestamp for consequential mutations; no secrets stored |
| Errors | Structured envelopes with correlation IDs; no stack traces to clients |
| Demo isolation | Seeder refuses production (`FICO_DEMO_GUARD`); demo accounts only with `FICO_DEMO_MODE` |

## OWASP Top-10 alignment notes

- **A01 Broken access control**: object ownership + district checks; farmer scope via profile
  join; review of every new route is a review requirement.
- **A02 Cryptographic failures**: scrypt passwords; tokens hashed at rest; no secrets in code
  (`.env.example` documents required variables; JWT secret must be replaced in production).
- **A03 Injection**: SQLAlchemy bound parameters everywhere; no string-built SQL.
- **A04 Insecure design**: statistical outputs cannot be overridden by the assistant
  (read-only context); approved designs immutable.
- **A05 Misconfiguration**: secure defaults in `config.py`; production flags change headers.
- **A07 Auth failures**: rate limiting, lockout counters, MFA gating for privileged roles in
  production (`FICO_MFA_REQUIRED_ROLES`).
- **A08 Integrity failures**: evidence checksums; design/frame hashes; dataset hash per run.
- **A10 SSRF**: no user-supplied URLs are fetched; external sources are fixed adapters.

## Known gaps (documented, unresolved)

1. **Tokens in localStorage** — production should use httpOnly cookies + CSRF tokens; the
   offline PWA path needs a documented dual-token design (AD-11).
2. **No dependency scanning in the sandbox CI** — `pip-audit`/`npm audit` wired in the GitHub
   Actions workflow; local runs may hit network limits.
3. **No MFA second factor implemented** — the flag and gating exist; a TOTP implementation is
   required before production.
4. **MinIO/S3 path** unexercised (filesystem store used); signed-URL expiry not yet wired.
5. **Backup encryption** not implemented; scripts exist (`infra/scripts/backup.sh`).
6. **Log retention/minimisation policies** are configurable but not enforced automatically.

## Compliance boundary

Indian data-protection obligations (e.g. DPDP Act) and GIGW accessibility/security guidance
**require formal assessment**. This repository implements engineering practices that support
such an assessment but makes no compliance or certification claim.
