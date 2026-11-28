#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for isbn-10-13-convert."""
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

REQUIRED_INPUTS = ["isbn_text", "output_mode"]


def _cd10(b9: str) -> str:
    r = (11 - (sum(int(c) * (10 - i) for i, c in enumerate(b9)) % 11)) % 11
    return "X" if r == 10 else str(r)


def _cd13(b12: str) -> str:
    return str((10 - (sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(b12)) % 10)) % 10)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    clean = re.sub(r"[\s\-]", "", str(case_input["isbn_text"])).upper()
    if len(clean) == 10 and clean[:9].isdigit() and clean[9] in "0123456789X":
        if _cd10(clean[:9]) == clean[9]:
            i13 = "978" + clean[:9] + _cd13("978" + clean[:9])
            return json.dumps({"isbn13": i13, "isbn10": clean, "valid": True}, sort_keys=True)
    elif len(clean) == 13 and clean.isdigit() and clean.startswith(("978", "979")):
        if _cd13(clean[:12]) == clean[12]:
            i10 = (clean[3:12] + _cd10(clean[3:12])) if clean.startswith("978") else None
            return json.dumps({"isbn13": clean, "isbn10": i10, "valid": True}, sort_keys=True)
    return json.dumps({"isbn13": None, "isbn10": None, "valid": False}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
