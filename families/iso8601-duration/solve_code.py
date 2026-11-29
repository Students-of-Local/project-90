#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for iso8601-duration."""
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

REQUIRED_INPUTS = ["duration_text", "unit_policy"]
TOKEN_RE = re.compile(r"(\d+)\s*(yrs?|years?|mo|months?|weeks?|w|days?|d|hrs?|hours?|h|mins?|minutes?|m|secs?|seconds?|s)\b", re.I)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    raw = str(case_input["duration_text"]).strip()
    if any(w in raw.lower() for w in ("half", "one", "two", "three", "four", "five", "six", ".5")):
        return json.dumps({"abstain": True, "reason": "fractional or word duration"})
    matches = TOKEN_RE.findall(raw)
    if not matches:
        return json.dumps({"abstain": True, "reason": "no numeric duration tokens"})
    y = mo = w = d = h = mi = s = 0
    for num_s, unit in matches:
        v = int(num_s)
        u = unit.lower()
        if u.startswith("y"): y += v
        elif u.startswith("mo"): mo += v
        elif u.startswith("w"): w += v
        elif u.startswith("d"): d += v
        elif u.startswith("h"): h += v
        elif u.startswith("m"): mi += v
        elif u.startswith("s"): s += v
    if w > 0 and (y, mo, d, h, mi, s) == (0, 0, 0, 0, 0, 0):
        return f"P{w}W"
    total_s = (((d * 24 + h) * 60 + mi) * 60) + s
    d, rem = divmod(total_s, 86400)
    h, rem = divmod(rem, 3600)
    mi, s = divmod(rem, 60)
    dp = f"{f'{y}Y' if y else ''}{f'{mo}M' if mo else ''}{f'{d}D' if d else ''}"
    tp = f"{f'{h}H' if h else ''}{f'{mi}M' if mi else ''}{f'{s}S' if s else ''}"
    return f"P{dp}{'T' + tp if tp else ''}" if (dp or tp) else "PT0S"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
