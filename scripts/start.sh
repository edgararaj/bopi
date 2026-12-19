#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PID_FILE="$ROOT/.automation-server.pid"
LOG_FILE="$ROOT/data/logs/server.log"

if [ -f "$PID_FILE" ]; then
  OLD_PID="$(cat "$PID_FILE")"
  if [[ "$OLD_PID" =~ ^[0-9]+$ ]] && kill -0 "$OLD_PID" 2>/dev/null; then
    echo "Automation server is already running (PID $OLD_PID)."
    exit 0
  fi
  rm -f "$PID_FILE"
fi

if [ ! -f .env ]; then
  cp .env.example .env
fi
if [ ! -x .venv/bin/uvicorn ]; then
  echo "Dependencies are not installed. Run ./.scripts/install.sh first." >&2
  exit 1
fi

while IFS='=' read -r KEY VALUE; do
  KEY="$(printf '%s' "$KEY" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')"
  VALUE="$(printf '%s' "$VALUE" | sed 's/^["'"'"']//;s/["'"'"']$//')"
  case "$KEY" in
    ''|\#*) ;;
    *) export "$KEY=$VALUE" ;;
  esac
done <"$ROOT/.env"

export FLOW_DIRECTORY="$ROOT/flow_definitions"
export BROWSER_PROFILE_DIR="$ROOT/data/browser_profile"
export LOG_DIRECTORY="$ROOT/data/logs"
export TRACE_DIRECTORY="$ROOT/data/traces"

mkdir -p "$ROOT/data/browser_profile" "$ROOT/data/logs" "$ROOT/data/traces"

nohup "$ROOT/.venv/bin/uvicorn" app.main:app \
  --app-dir "$ROOT/server" \
  --host "${SERVER_HOST:-0.0.0.0}" \
  --port "${SERVER_PORT:-8000}" \
  >>"$LOG_FILE" 2>&1 &

SERVER_PID="$!"
echo "$SERVER_PID" >"$PID_FILE"

DISPLAY_HOST="${SERVER_HOST:-127.0.0.1}"
if [ "$DISPLAY_HOST" = "0.0.0.0" ]; then
  DISPLAY_HOST="127.0.0.1"
fi

for _ in {1..30}; do
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Automation server exited during startup. Check $LOG_FILE." >&2
    exit 1
  fi
  if [ -n "${API_AUTH_TOKEN:-}" ]; then
    READY="$(curl -sSf -H "Authorization: Bearer $API_AUTH_TOKEN" "http://127.0.0.1:${SERVER_PORT:-8000}/openapi.json" 2>/dev/null | grep -F '"title":"Playwright Automation Server"' || true)"
  else
    READY="$(curl -sSf "http://127.0.0.1:${SERVER_PORT:-8000}/openapi.json" 2>/dev/null | grep -F '"title":"Playwright Automation Server"' || true)"
  fi
  if [ -n "$READY" ]; then
    echo "Automation server started (PID $SERVER_PID, http://$DISPLAY_HOST:${SERVER_PORT:-8000})."
    exit 0
  fi
  sleep 0.2
done

echo "Automation server did not become healthy. Check $LOG_FILE." >&2
exit 1
