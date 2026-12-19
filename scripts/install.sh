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

# --- Dedicated browser profile + uBlock Origin Lite ---------------------------
BROWSER_PROFILE_PATH="$ROOT/data/browser-profile"
EXTENSION_PATH="$ROOT/data/extensions/ublock-lite"

mkdir -p "$BROWSER_PROFILE_PATH" "$(dirname "$EXTENSION_PATH")"

if [ ! -f "$EXTENSION_PATH/manifest.json" ]; then
  echo "Downloading uBlock Origin Lite..."
  ".venv/bin/python" - "$EXTENSION_PATH" <<'PY'
import io, json, shutil, sys, urllib.request, zipfile
from pathlib import Path

dest = Path(sys.argv[1])
api = "https://api.github.com/repos/uBlockOrigin/uBOL-home/releases/latest"
req = urllib.request.Request(api, headers={"User-Agent": "install-script"})
with urllib.request.urlopen(req, timeout=60) as r:
    release = json.load(r)

asset = next(
    (a for a in release["assets"] if a["name"].endswith(".chromium.zip")), None
)
if asset is None:
    sys.exit("Could not find a chromium zip in the latest uBOL release")

print(f"Fetching {asset['name']}")
req = urllib.request.Request(
    asset["browser_download_url"], headers={"User-Agent": "install-script"}
)
with urllib.request.urlopen(req, timeout=120) as r:
    data = r.read()

if dest.exists():
    shutil.rmtree(dest)
dest.mkdir(parents=True)
with zipfile.ZipFile(io.BytesIO(data)) as z:
    z.extractall(dest)

# Some zips nest everything in one top-level folder; flatten if so
if not (dest / "manifest.json").exists():
    subdirs = [p for p in dest.iterdir() if p.is_dir()]
    if len(subdirs) == 1 and (subdirs[0] / "manifest.json").exists():
        for item in subdirs[0].iterdir():
            shutil.move(str(item), dest / item.name)
        subdirs[0].rmdir()

if not (dest / "manifest.json").exists():
    sys.exit("manifest.json not found after extraction")
PY
else
  echo "uBlock Origin Lite already present, skipping download."
fi

set_env() {
  # set_env KEY VALUE: set only if missing or empty in .env
  if grep -qE "^$1=.+" .env; then
    return
  fi
  sed -i "/^$1=/d" .env
  echo "$1=$2" >> .env
}
set_env BROWSER_PROFILE_DIR "$BROWSER_PROFILE_PATH"
set_env BROWSER_PROFILE_NAME ""
set_env UBLOCK_EXTENSION_DIR "$EXTENSION_PATH"
# -------------------------------------------------------------------------------

mkdir -p data/logs data/traces

echo "Installation complete."
