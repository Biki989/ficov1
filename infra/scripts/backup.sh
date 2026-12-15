#!/usr/bin/env bash
# FICO database backup (Postgres deployment; SQLite path also supported).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${1:-$ROOT/backups/fico-$(date +%Y%m%d-%H%M%S).sql.gz}"
mkdir -p "$(dirname "$OUT")"

URL="${FICO_DATABASE_URL:-}"
case "$URL" in
  postgresql*)
    docker compose exec -T db pg_dump -U fico fico | gzip > "$OUT"
    echo "Postgres backup written: $OUT" ;;
  sqlite*)
    DB_PATH="${URL#sqlite:///}"
    [ -f "$DB_PATH" ] || DB_PATH="$ROOT/services/api/fico.db"
    gzip -c "$DB_PATH" > "$OUT"
    echo "SQLite backup written: $OUT" ;;
  *)
    echo "Set FICO_DATABASE_URL (postgresql://… or sqlite:///…) or run from compose." >&2
    exit 1 ;;
esac

# Evidence store is backed up alongside (rsync-friendly).
if [ -d "$ROOT/services/api/evidence-store" ]; then
  tar czf "${OUT%.sql.gz}.evidence.tar.gz" -C "$ROOT/services/api" evidence-store
  echo "Evidence store archived: ${OUT%.sql.gz}.evidence.tar.gz"
fi
