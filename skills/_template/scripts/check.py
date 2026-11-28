#!/usr/bin/env python3
"""Deterministic two-layer checker template for a Project 90 skill.

Layer 1 (`runtime`): sees ONLY case["input"] and candidate output. Prints FIX: lines on failure.
Layer 2 (`grade`):   runs Layer 1 + hidden ground-truth assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    """Return a list of FIX: strings. Empty list means runtime check passed."""
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Return a list of FAIL: strings (includes runtime checks + hidden expected checks)."""
    errors = check_runtime(case["input"], output)
    # Add hidden semantic checks against case["expected"] here.
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
