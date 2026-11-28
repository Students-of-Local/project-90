#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for isin-check-digit."""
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
import re

REQUIRED_INPUTS = ["isin_text", "input_kind"]


def _cd(body11: str) -> str:
    exp = "".join(str(ord(c) - 55) if c.isalpha() else c for c in body11)
    tot = 0
    for i, ch in enumerate(reversed(exp)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d = (d // 10) + (d % 10)
        tot += d
    return str((10 - (tot % 10)) % 10)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    s = re.sub(r"\s+", "", str(case_input["isin_text"])).upper()
    if case_input["input_kind"] == "body_11" or len(s) == 11:
        b11 = s[:11]
        return json.dumps({"isin": b11 + _cd(b11), "valid": True}, sort_keys=True)
    b11 = s[:11]
    cd = _cd(b11)
    return json.dumps({"isin": b11 + cd, "valid": s[11] == cd}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
