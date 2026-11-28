#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for bcp47-tag-canonicalize."""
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
import importlib.util

REQUIRED_INPUTS = ["tag_text", "canonical_form"]
_spec = importlib.util.spec_from_file_location("_b27c", REPO_ROOT / "families" / "bcp47-tag-canonicalize" / "check.py")
assert _spec and _spec.loader
_m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    res = _m.canonicalize_bcp47(str(case_input["tag_text"]))
    return res if res is not None else json.dumps({"abstain": True, "reason": "invalid tag"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
