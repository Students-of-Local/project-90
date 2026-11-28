#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for lei-validate-extract."""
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

REQUIRED_INPUTS = ["counterparty_text", "validation_mode"]
LEI_PAT = re.compile(r"\b([A-Za-z0-9]{18}\d{2})\b")


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    m = LEI_PAT.search(str(case_input["counterparty_text"]))
    if not m:
        return json.dumps({"abstain": True, "reason": "no LEI found"})
    lei = m.group(1).upper()
    exp = "".join(str(ord(c) - 55) if c.isalpha() else c for c in lei)
    return json.dumps({"lei": lei, "valid": int(exp) % 97 == 1}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
