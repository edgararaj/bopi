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

if [ "$(id -u)" -ne 0 ]; then
  sudo -A "$ROOT/.venv/bin/python" -m playwright install-deps chromium
else
  ".venv/bin/python" -m playwright install-deps chromium
fi
".venv/bin/python" -m playwright install chromium

mkdir -p data/browser_profile data/logs data/traces

echo "Installation complete."
