#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for openapi-path-item."""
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

REQUIRED_INPUTS = ["route_spec", "openapi_version"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    spec = str(case_input["route_spec"])
    m = re.search(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[^\s\.]+)", spec, re.I)
    mr = re.search(r"Responses:\s*([0-9,\s]+)", spec)
    if not m or not mr:
        return json.dumps({"abstain": True, "reason": "unparsed route prose"})
    method = m.group(1).lower()
    path = m.group(2)
    codes = re.findall(r"\d{3}", mr.group(1))
    doc = {
        "openapi": "3.1.1",
        "info": {"title": "API", "version": "1.0.0"},
        "paths": {path: {method: {"responses": {c: {"description": f"HTTP {c}"} for c in codes}}}},
    }
    return json.dumps(doc, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
