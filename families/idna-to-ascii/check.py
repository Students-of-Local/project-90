#!/usr/bin/env python3
"""Deterministic checker for idna-to-ascii (IDNA2008 RFC 5891 + UTS #46 non-transitional via idna==3.20)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import idna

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

REQUIRED_INPUTS = ["domain", "uts46_mode"]
ASCII_DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?)+$")


def to_ascii_idna2008(domain: str) -> dict[str, Any]:
    """Convert Unicode domain to IDNA2008 + UTS #46 non-transitional A-label ASCII form."""
    try:
        encoded = idna.encode(domain.strip(), uts46=True, transitional=False).decode("ascii")
        return {"ascii": encoded, "valid": True}
    except Exception:
        return {"ascii": None, "valid": False}


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"ascii", "valid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    asc = obj["ascii"]
    if obj["valid"]:
        if not isinstance(asc, str) or not ASCII_DOMAIN_RE.match(asc):
            fixes.append("FIX: Valid IDNA domain must be lowercase ASCII LDH/A-label hostname.")
    else:
        if asc is not None:
            fixes.append("FIX: Invalid IDNA domain must set 'ascii' to null.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"ascii", "valid"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
