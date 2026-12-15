#!/usr/bin/env bash
# FICO local development helper (Linux/macOS).
#   ./infra/scripts/dev.sh backend|frontend|worker|seed|tests|reset
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

case "${1:-help}" in
  backend)
    cd "$ROOT/services/api"
    [ -f fico.db ] || python -m app.seed
    exec uvicorn app.main:app --port 8000 --reload ;;
  frontend)
    cd "$ROOT/apps/web"
    [ -d node_modules ] || npm install
    exec npm run dev ;;
  worker)
    cd "$ROOT/services/worker" && exec python worker.py ;;
  seed)
    cd "$ROOT/services/api" && python -m app.seed ;;
  tests)
    cd "$ROOT" && python -m pytest services/api/tests tests/statistical -q ;;
  reset)
    cd "$ROOT/services/api" && rm -f fico.db && python -m app.seed ;;
  *)
    echo "usage: $0 backend|frontend|worker|seed|tests|reset" ;;
esac
