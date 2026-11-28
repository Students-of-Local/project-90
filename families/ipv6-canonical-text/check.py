#!/usr/bin/env python3
"""Deterministic checker for ipv6-canonical-text (RFC 5952 §4)."""
from __future__ import annotations

import ipaddress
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

REQUIRED_INPUTS = ["ipv6_text", "format_profile"]


def rfc5952_canonical(addr_str: str) -> str | None:
    """Strict RFC 5952 §4 canonical IPv6 text representation (own implementation)."""
    try:
        addr = ipaddress.IPv6Address(addr_str.strip())
    except Exception:
        return None
    val = int(addr)
    groups = [(val >> (16 * (7 - i))) & 0xFFFF for i in range(8)]

    # RFC 5952 §5: IPv4-mapped addresses ::ffff:a.b.c.d
    if groups[:5] == [0, 0, 0, 0, 0] and groups[5] == 0xFFFF:
        ipv4 = ipaddress.IPv4Address(val & 0xFFFFFFFF)
        return f"::ffff:{ipv4}"

    # RFC 5952 §4.2.1–§4.2.3: find longest run of consecutive 0 groups with length >= 2 (leftmost tie-break)
    best_start, best_len = -1, 0
    i = 0
    while i < 8:
        if groups[i] == 0:
            j = i
            while j < 8 and groups[j] == 0:
                j += 1
            run_len = j - i
            if run_len >= 2 and run_len > best_len:
                best_start, best_len = i, run_len
            i = j
        else:
            i += 1

    # RFC 5952 §4.1 + §4.3: suppress leading zeros, lowercase hex
    hex_groups = [f"{g:x}" for g in groups]
    if best_len >= 2:
        left = ":".join(hex_groups[:best_start])
        right = ":".join(hex_groups[best_start + best_len :])
        return f"{left}::{right}"
    return ":".join(hex_groups)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"canonical", "valid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    can = obj["canonical"]
    if obj["valid"]:
        if not isinstance(can, str) or not can:
            fixes.append("FIX: Valid IPv6 must include canonical string.")
        else:
            re_can = rfc5952_canonical(can)
            if re_can is None:
                fixes.append(f"FIX: 'canonical' is not a valid IPv6 address: {can!r}.")
            elif re_can != can:
                fixes.append(f"FIX: 'canonical' is not in strict RFC 5952 form (expected {re_can!r}).")
    else:
        if can is not None:
            fixes.append("FIX: Invalid IPv6 must set 'canonical' to null.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"canonical", "valid"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
