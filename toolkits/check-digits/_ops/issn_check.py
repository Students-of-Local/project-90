#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for issn-check-digit."""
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

REQUIRED_INPUTS = ["issn_text", "normalize_format"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    clean = re.sub(r"[^0-9xX]", "", str(case_input["issn_text"])).upper()
    b7, given = clean[:7], clean[7]
    rem = sum(int(c) * (8 - i) for i, c in enumerate(b7)) % 11
    cd = "0" if rem == 0 else ("X" if 11 - rem == 10 else str(11 - rem))
    return json.dumps({"issn": f"{b7[:4]}-{b7[4:]}{cd}", "valid": cd == given, "check_digit": cd}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
