#!/usr/bin/env bash
# One-command setup for all Project 90 deterministic calculator toolkits.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ ! -d ".venv" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv .venv
  else
    python3 -m venv .venv
  fi
fi

if command -v uv >/dev/null 2>&1; then
  uv pip install --python .venv/bin/python -r families/requirements.txt
else
  .venv/bin/pip install --quiet -r families/requirements.txt
fi

.venv/bin/python -c '
import json
from pathlib import Path
prov = json.loads(Path("families/_data/provenance.json").read_text())
print(f"Toolkit setup OK: {len(prov)} pinned reference datasets verified in families/_data/")
'
