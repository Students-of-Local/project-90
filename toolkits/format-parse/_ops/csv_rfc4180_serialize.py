#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for csv-rfc4180-serialize."""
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
import csv
import io

REQUIRED_INPUTS = ["columns", "records"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    cols = case_input["columns"]
    recs = case_input["records"]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=",", quotechar='"', doublequote=True, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerow(cols)
    for rec in recs:
        w.writerow([str(rec.get(c, "")) for c in cols])
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
