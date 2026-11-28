#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for spdx-expression-normalize."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import re
from families._common import DATA_DIR

REQUIRED_INPUTS = ["license_text", "spdx_version"]
_DATA = json.loads((DATA_DIR / "spdx-licenses-v3.29.0.json").read_text(encoding="utf-8"))
_BY_NAME = {}
for _lic in _DATA.get("licenses", []):
    _BY_NAME[_lic["licenseId"].lower()] = _lic["licenseId"]
    _BY_NAME[_lic["name"].lower()] = _lic["licenseId"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    raw = str(case_input["license_text"]).strip()
    cleaned = re.sub(r"^(?:Licensed under(?: the)?|Released under(?: the)?|License:)\s+", "", raw, flags=re.I).rstrip(".").strip()
    if cleaned.lower() in _BY_NAME:
        return _BY_NAME[cleaned.lower()]
    return json.dumps({"abstain": True, "reason": "informal or compound license prose"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
