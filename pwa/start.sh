#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

npm run build
python3 serve.py --directory dist --host 0.0.0.0 --port 8080
