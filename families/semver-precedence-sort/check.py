#!/usr/bin/env python3
"""Deterministic checker for semver-precedence-sort (SemVer 2.0.0 §2, §9–§11)."""
from __future__ import annotations

import functools
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["versions", "order"]
# Official SemVer 2.0.0 FAQ regex
SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?P<buildmetadata>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)


def _cmp_semver(a: str, b: str) -> int:
    """SemVer 2.0.0 §11 exact precedence comparison (build metadata ignored)."""
    ma = SEMVER_RE.match(a)
    mb = SEMVER_RE.match(b)
    assert ma is not None and mb is not None
    ca = (int(ma.group("major")), int(ma.group("minor")), int(ma.group("patch")))
    cb = (int(mb.group("major")), int(mb.group("minor")), int(mb.group("patch")))
    if ca != cb:
        return -1 if ca < cb else 1
    pa, pb = ma.group("prerelease"), mb.group("prerelease")
    if pa is None and pb is None:
        return 0
    if pa is None:
        return 1  # release > pre-release (§11.3)
    if pb is None:
        return -1
    ida = pa.split(".")
    idb = pb.split(".")
    for x, y in zip(ida, idb):
        if x == y:
            continue
        nx, ny = x.isdigit(), y.isdigit()
        if nx and ny:
            return -1 if int(x) < int(y) else 1
        if nx != ny:
            return -1 if nx else 1  # numeric < non-numeric (§11.4.3)
        return -1 if x < y else 1  # ASCII lex (§11.4.2)
    if len(ida) != len(idb):
        return -1 if len(ida) < len(idb) else 1  # larger set > smaller (§11.4.4)
    return 0


def sort_semver_list(versions: list[str]) -> dict[str, list[str]]:
    valid: list[str] = []
    invalid: list[str] = []
    for v in versions:
        if isinstance(v, str) and SEMVER_RE.match(v):
            valid.append(v)
        else:
            invalid.append(v)
    # Stable sort by SemVer §11 precedence
    valid_sorted = sorted(valid, key=functools.cmp_to_key(_cmp_semver))
    return {"sorted": valid_sorted, "invalid": invalid}


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"sorted", "invalid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["sorted"], list) or not all(isinstance(x, str) for x in obj["sorted"]):
        fixes.append("FIX: 'sorted' must be a JSON list of strings.")
    if not isinstance(obj["invalid"], list) or not all(isinstance(x, str) for x in obj["invalid"]):
        fixes.append("FIX: 'invalid' must be a JSON list of strings.")
    if not fixes:
        for s in obj["sorted"]:
            if not SEMVER_RE.match(s):
                fixes.append(f"FIX: Invalid SemVer 2.0.0 string {s!r} placed in 'sorted'.")
        for s in obj["invalid"]:
            if SEMVER_RE.match(s):
                fixes.append(f"FIX: Valid SemVer 2.0.0 string {s!r} placed in 'invalid'.")
        if not fixes:
            for x, y in zip(obj["sorted"], obj["sorted"][1:]):
                if _cmp_semver(x, y) > 0:
                    fixes.append(f"FIX: 'sorted' violates SemVer §11 order: {x!r} > {y!r}.")
                    break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"sorted", "invalid"})
    assert obj is not None
    exp = case["expected"]
    # For sorted list: check multiset equality + §11 monotonic order (handles build-metadata ties cleanly)
    if sorted(obj["sorted"]) != sorted(exp["sorted"]):
        return ["FAIL: 'sorted' does not contain the exact expected valid SemVer strings."]
    for x, y in zip(obj["sorted"], obj["sorted"][1:]):
        if _cmp_semver(x, y) > 0:
            return [f"FAIL: Precedence error: {x!r} > {y!r}."]
    if obj["invalid"] != exp["invalid"]:
        return [f"FAIL: 'invalid' list mismatch: expected {exp['invalid']!r}, got {obj['invalid']!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
