#!/usr/bin/env bash
# FICO database restore. Usage: ./infra/scripts/restore.sh backup.sql.gz [evidence.tar.gz]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BACKUP="${1:?usage: restore.sh backup.sql.gz [evidence.tar.gz]}"

case "$BACKUP" in
  *.sql.gz)
    gunzip -c "$BACKUP" | docker compose exec -T db psql -U fico -d fico
    echo "Postgres restored from $BACKUP" ;;
  *.db.gz)
    DB="${FICO_DATABASE_URL#sqlite:///}"
    [ -n "$DB" ] || DB="$ROOT/services/api/fico.db"
    gunzip -c "$BACKUP" > "$DB"
    echo "SQLite restored to $DB" ;;
  *)
    echo "Unknown backup format: $BACKUP" >&2; exit 1 ;;
esac

if [ -n "${2:-}" ]; then
  tar xzf "$2" -C "$ROOT/services/api"
  echo "Evidence store restored from $2"
fi
echo "NOTE: run 'python -m app.seed' is NOT required after a restore (data included)."
