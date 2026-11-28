#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for rfc3339-validate-repair."""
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

REQUIRED_INPUTS = ["raw_timestamp", "preserve_offset"]
TS_RE = re.compile(
    r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})[T\s](\d{1,2}):(\d{1,2}):(\d{1,2})(?:[.,](\d+))?\s*(Z|UTC|[+-]\d{1,2}(?::?\d{2})?)$",
    re.I,
)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    m = TS_RE.match(str(case_input["raw_timestamp"]).strip())
    if not m:
        return json.dumps({"abstain": True, "reason": "unparsed timestamp"})
    y, mo, d, h, mi, s, frac, off = m.groups()
    off_u = off.upper()
    if off_u in ("Z", "UTC"):
        off_fmt = "Z"
    else:
        sign = off_u[0]
        rest = off_u[1:].replace(":", "")
        if len(rest) <= 2:
            off_fmt = f"{sign}{int(rest):02d}:00"
        else:
            off_fmt = f"{sign}{rest[:2]}:{rest[2:]}"
    f_str = f".{frac}" if frac else ""
    return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}T{int(h):02d}:{int(mi):02d}:{int(s):02d}{f_str}{off_fmt}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
