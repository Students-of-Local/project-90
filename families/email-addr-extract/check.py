#!/usr/bin/env python3
"""Deterministic checker for email-addr-extract (RFC 5322 §3.4.1 dot-atom subset; RFC 5321 §4.5.3.1 limits)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
    parse_sendback,
    parse_strict_json,
)

REQUIRED_INPUTS = ["text", "deobfuscate"]
# RFC 5322 §3.4.1 dot-atom local-part + LDH domain (quoted-string local parts out of scope; documented in README)
ATEXT = r"[A-Za-z0-9!#$%&'*+\-/=?^_`{|}~]"
DOT_ATOM_LOCAL = re.compile(rf"^{ATEXT}+(?:\.{ATEXT}+)*$")
LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?"
DOMAIN_RE = re.compile(rf"^{LABEL}(?:\.{LABEL})+$")


def is_valid_addr_spec(addr: str) -> bool:
    if not isinstance(addr, str) or len(addr) > 254 or addr.count("@") != 1:
        return False
    local, domain = addr.split("@", 1)
    if not (1 <= len(local) <= 64) or not (1 <= len(domain) <= 255):
        return False
    return bool(DOT_ATOM_LOCAL.match(local) and DOMAIN_RE.match(domain))


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_sendback(output) is not None:
        return []
    val, err = parse_strict_json(output)
    if err:
        return [err]
    if not isinstance(val, list):
        return ["FIX: Output must be a JSON list of RFC 5322 addr-spec strings in order of appearance."]
    fixes: list[str] = []
    for idx, item in enumerate(val):
        if not isinstance(item, str) or not is_valid_addr_spec(item):
            fixes.append(f"FIX: Element {idx} ({item!r}) is not a valid RFC 5322/5321 addr-spec.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    val, _ = parse_strict_json(output)
    if val != case["expected"]:
        return [f"FAIL: Expected addr-specs {case['expected']!r}, got {val!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
