#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for ipv6-canonical-text."""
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
import ipaddress

REQUIRED_INPUTS = ["ipv6_text", "format_profile"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    try:
        addr = ipaddress.IPv6Address(str(case_input["ipv6_text"]).strip())
    except Exception:
        return json.dumps({"canonical": None, "valid": False}, sort_keys=True)
    val = int(addr)
    groups = [(val >> (16 * (7 - i))) & 0xFFFF for i in range(8)]
    if groups[:5] == [0, 0, 0, 0, 0] and groups[5] == 0xFFFF:
        return json.dumps({"canonical": f"::ffff:{ipaddress.IPv4Address(val & 0xFFFFFFFF)}", "valid": True}, sort_keys=True)
    best_s, best_l, i = -1, 0, 0
    while i < 8:
        if groups[i] == 0:
            j = i
            while j < 8 and groups[j] == 0:
                j += 1
            if j - i >= 2 and (j - i) > best_l:
                best_s, best_l = i, j - i
            i = j
        else:
            i += 1
    hx = [f"{g:x}" for g in groups]
    can = f"{':'.join(hx[:best_s])}::{':'.join(hx[best_s + best_l:])}" if best_l >= 2 else ":".join(hx)
    return json.dumps({"canonical": can, "valid": True}, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
