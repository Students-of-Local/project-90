#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for ndc-10-to-11."""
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
REQUIRED_INPUTS = ["hyphenated_ndc10", "output_format"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    p = str(case_input["hyphenated_ndc10"]).strip().split("-")
    lens = tuple(len(x) for x in p)
    if lens == (4, 4, 2): return f"0{p[0]}-{p[1]}-{p[2]}"
    if lens == (5, 3, 2): return f"{p[0]}-0{p[1]}-{p[2]}"
    if lens == (5, 4, 1): return f"{p[0]}-{p[1]}-0{p[2]}"
    return json.dumps({"abstain": True, "reason": "bad ndc10 format"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
