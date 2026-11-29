#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for iso-week-date."""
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
import datetime as dt

REQUIRED_INPUTS = ["calendar_date", "date_order"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    raw = str(case_input["calendar_date"]).strip()
    order = str(case_input["date_order"]).strip().upper()
    fmts = {"YMD": ["%Y-%m-%d"], "MDY": ["%m/%d/%Y"], "DMY": ["%d.%m.%Y", "%d %b %Y", "%d/%m/%Y"]}
    for fmt in fmts.get(order, []) + ["%Y-%m-%d", "%d %b %Y", "%d.%m.%Y", "%m/%d/%Y"]:
        try:
            d = dt.datetime.strptime(raw, fmt).date()
            iy, iw, iday = d.isocalendar()
            return f"{iy:04d}-W{iw:02d}-{iday}"
        except ValueError:
            continue
    return json.dumps({"abstain": True, "reason": "unparseable date"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
