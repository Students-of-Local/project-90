#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for ics-rrule-expand."""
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
from dateutil.rrule import rrulestr

REQUIRED_INPUTS = ["dtstart", "rrule", "count"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    start = dt.datetime.fromisoformat(str(case_input["dtstart"]))
    rule = rrulestr(str(case_input["rrule"]), dtstart=start)
    cnt = int(case_input["count"])
    out = []
    for occ in rule:
        out.append(occ.date().isoformat())
        if len(out) >= cnt:
            break
    return json.dumps(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
