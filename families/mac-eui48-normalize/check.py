#!/usr/bin/env python3
"""Deterministic checker for mac-eui48-normalize (IEEE Std 802 EUI-48)."""
from __future__ import annotations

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

REQUIRED_INPUTS = ["mac_text", "canonical_style"]
CANON_MAC_RE = re.compile(r"^[0-9a-f]{2}(?::[0-9a-f]{2}){5}$")


def normalize_eui48(raw: str) -> dict[str, Any]:
    hex_only = re.sub(r"[:\-\.\s]", "", raw.strip()).lower()
    if len(hex_only) != 12 or not all(c in "0123456789abcdef" for c in hex_only):
        raise ValueError(f"Invalid EUI-48 MAC: {raw!r}")
    octets = [hex_only[i : i + 2] for i in range(0, 12, 2)]
    first = int(octets[0], 16)
    return {
        "canonical": ":".join(octets),
        "multicast": bool(first & 0x01),
        "locally_administered": bool(first & 0x02),
    }


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"canonical", "multicast", "locally_administered"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    mac = obj["canonical"]
    if not isinstance(mac, str) or not CANON_MAC_RE.match(mac):
        fixes.append("FIX: 'canonical' must be lowercase colon-separated EUI-48 'aa:bb:cc:dd:ee:ff'.")
    if not isinstance(obj["multicast"], bool):
        fixes.append("FIX: 'multicast' must be a JSON boolean.")
    if not isinstance(obj["locally_administered"], bool):
        fixes.append("FIX: 'locally_administered' must be a JSON boolean.")
    if not fixes:
        first = int(mac[:2], 16)
        if bool(first & 0x01) != obj["multicast"]:
            fixes.append("FIX: 'multicast' bit (LSB of first octet) disagrees with 'canonical'.")
        if bool(first & 0x02) != obj["locally_administered"]:
            fixes.append("FIX: 'locally_administered' bit (bit 1 of first octet) disagrees with 'canonical'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"canonical", "multicast", "locally_administered"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
