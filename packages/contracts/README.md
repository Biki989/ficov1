# packages/contracts

Shared API contract artifacts for frontend/backend agreement.

Current approach (v1.0.0): the backend serves the authoritative OpenAPI 3.1 schema at
`http://localhost:8000/openapi.json`; the frontend hand-writes narrow response types in
`apps/web/lib/api.ts` and feature modules.

Planned (see NEXT_STEPS.md P3-20): generate TypeScript types into this package with
`openapi-typescript` so contract drift fails CI:

    npx openapi-typescript http://localhost:8000/openapi.json -o types.gen.ts

Until generated types land, changing any router response shape requires updating the
matching frontend type in the same change set.
