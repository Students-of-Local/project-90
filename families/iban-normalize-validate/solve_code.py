#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for iban-normalize-validate."""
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
import schwifty

REQUIRED_INPUTS = ["iban_text", "format_mode"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    compact = re.sub(r"[\s\-]+", "", str(case_input["iban_text"])).upper()
    country = compact[:2]
    valid = False
    try:
        ib = schwifty.IBAN(compact, allow_invalid=False)
        valid = bool(ib.is_valid)
    except Exception:
        valid = False
    return json.dumps({"iban": compact, "country": country, "valid": valid}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
