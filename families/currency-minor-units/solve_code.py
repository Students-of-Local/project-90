#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for currency-minor-units."""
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
from decimal import Decimal
import re
from families._common import DATA_DIR

REQUIRED_INPUTS = ["amount_text", "currency_hint"]
_TABLE = json.loads((DATA_DIR / "iso4217-minor-units.json").read_text(encoding="utf-8"))["currencies"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    ccy = str(case_input["currency_hint"]).strip().upper()
    amt_raw = str(case_input["amount_text"]).strip()
    m = re.search(r"([0-9][0-9,\.]*)", amt_raw)
    if not m or ccy not in _TABLE:
        return json.dumps({"abstain": True, "reason": "unparsed amount"})
    num_s = m.group(1)
    # Standard US-style parser (strips commas, treats dot as decimal) — fails on European 1.234,56!
    try:
        dec = Decimal(num_s.replace(",", ""))
    except Exception:
        return json.dumps({"abstain": True, "reason": "ambiguous locale separators"})
    exp = int(_TABLE[ccy]["minor_units"])
    minor = int((dec * (Decimal(10) ** exp)).to_integral_value())
    return json.dumps({"currency": ccy, "minor_units": minor}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
