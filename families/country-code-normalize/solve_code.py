#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for country-code-normalize."""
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
import pycountry

REQUIRED_INPUTS = ["country_text", "standard"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    try:
        c = pycountry.countries.lookup(str(case_input["country_text"]).strip())
        return json.dumps({"alpha2": c.alpha_2, "alpha3": c.alpha_3, "numeric": c.numeric}, sort_keys=True)
    except LookupError:
        return json.dumps({"abstain": True, "reason": "non-ISO country alias"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
