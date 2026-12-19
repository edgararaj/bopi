#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ ! -f .env ]; then
  cp .env.example .env
fi

if command -v apt-get >/dev/null 2>&1; then
  if [ "$(id -u)" -ne 0 ]; then
    if command -v sudo >/dev/null 2>&1; then
      sudo -A apt-get update
      sudo -A apt-get install -y ca-certificates curl python3 python3-venv python3-pip
    else
      echo "sudo is required to install system packages" >&2
      exit 1
    fi
  else
    apt-get update
    apt-get install -y ca-certificates curl python3 python3-venv python3-pip
  fi
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

".venv/bin/python" -m pip install --upgrade pip
".venv/bin/python" -m pip install -r server/requirements.txt
".venv/bin/python" -m pip install -r client/requirements.txt

CHROMIUM_EXECUTABLE_PATH=""
if [ -f .env ]; then
  CHROMIUM_EXECUTABLE_PATH="$(".venv/bin/python" - .env <<'PY'
import sys
from pathlib import Path

for raw_line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    line = raw_line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    if key.strip() == "CHROMIUM_EXECUTABLE_PATH":
        print(value.strip().strip("\"'"))
        break
PY
)"
fi

if [ -n "$CHROMIUM_EXECUTABLE_PATH" ]; then
  if [ ! -x "$CHROMIUM_EXECUTABLE_PATH" ]; then
    echo "Configured Chromium executable is not executable: $CHROMIUM_EXECUTABLE_PATH" >&2
    exit 1
  fi
  echo "Using configured Chromium executable: $CHROMIUM_EXECUTABLE_PATH"
else
  if [ "$(id -u)" -ne 0 ]; then
    sudo -A "$ROOT/.venv/bin/python" -m playwright install-deps chromium
  else
    ".venv/bin/python" -m playwright install-deps chromium
  fi
  ".venv/bin/python" -m playwright install chromium
fi

mkdir -p data/logs data/traces

echo "Installation complete."
