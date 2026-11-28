#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for cron-posix-schedule."""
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

REQUIRED_INPUTS = ["schedule_text", "run_time"]
DAYS = {"sunday": 0, "monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6}


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    sched = str(case_input["schedule_text"]).strip().lower()
    rt = str(case_input["run_time"]).strip()
    mt = re.match(r"^(\d{1,2}):(\d{2})$", rt)
    if not mt:
        return json.dumps({"abstain": True, "reason": "non-standard run_time expression"})
    hr, mi = int(mt.group(1)), int(mt.group(2))
    if sched == "every day":
        return f"{mi} {hr} * * *"
    if sched in ("monday through friday", "weekdays"):
        return f"{mi} {hr} * * 1-5"
    m_dow = re.match(r"^every (sunday|monday|tuesday|wednesday|thursday|friday|saturday)$", sched)
    if m_dow:
        return f"{mi} {hr} * * {DAYS[m_dow.group(1)]}"
    m_dom = re.match(r"^day (\d{1,2}) monthly$", sched)
    if m_dom:
        return f"{mi} {hr} {int(m_dom.group(1))} * *"
    return json.dumps({"abstain": True, "reason": "complex natural-language schedule"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
