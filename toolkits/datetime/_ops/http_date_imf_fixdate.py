#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for http-date-imf-fixdate."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import datetime as dt

REQUIRED_INPUTS = ["local_timestamp", "utc_offset"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    ts = str(case_input["local_timestamp"]).strip()
    off = str(case_input["utc_offset"]).strip()
    aware = dt.datetime.fromisoformat(ts + ("+00:00" if off == "Z" else off))
    u = aware.astimezone(dt.timezone.utc)
    return f"{DAYS[u.weekday()]}, {u.day:02d} {MONTHS[u.month - 1]} {u.year:04d} {u.hour:02d}:{u.minute:02d}:{u.second:02d} GMT"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
