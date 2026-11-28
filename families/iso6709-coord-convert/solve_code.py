#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for iso6709-coord-convert."""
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

REQUIRED_INPUTS = ["coord_text", "precision_dp"]
PART_RE = re.compile(r"(\d+)(?:°|d)\s*(\d+(?:\.\d+)?)[′']\s*(?:(\d+(?:\.\d+)?)[″\"]\s*)?([NSEW])", re.I)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    parts = PART_RE.findall(str(case_input["coord_text"]))
    if len(parts) != 2:
        return json.dumps({"abstain": True, "reason": "unparsed coord"})
    dp = int(case_input["precision_dp"])
    vals = []
    for d_s, m_s, s_s, hemi in parts:
        v = float(d_s) + float(m_s) / 60.0 + (float(s_s) / 3600.0 if s_s else 0.0)
        if hemi.upper() in ("S", "W"):
            v = -v
        vals.append(round(v, dp))
    return json.dumps({"lat": vals[0], "lon": vals[1]}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
