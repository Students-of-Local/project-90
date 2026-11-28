#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for npi-check-digit."""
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

REQUIRED_INPUTS = ["npi_text", "input_kind"]


def _cd(base9: str) -> str:
    tot = 24
    for i, ch in enumerate(reversed(base9)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            tot += (d // 10) + (d % 10)
        else:
            tot += d
    return str((10 - (tot % 10)) % 10)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    digits = re.sub(r"\D", "", str(case_input["npi_text"]))
    b9 = digits[:9]
    cd = _cd(b9)
    if case_input["input_kind"] == "base_9" or len(digits) == 9:
        return json.dumps({"npi": b9 + cd, "valid": True}, sort_keys=True)
    return json.dumps({"npi": b9 + cd, "valid": digits[9] == cd}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
