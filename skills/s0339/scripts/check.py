#!/usr/bin/env python3
"""Two-layer checker for s0339 (LAN subnet plan).

Layer 1 (runtime): sees only the input and the answer; checks JSON shape,
types and internal consistency of the subnet plan.
Layer 2 (grade): runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MASKS = {
    24: "255.255.255.0",
    25: "255.255.255.128",
    26: "255.255.255.192",
    27: "255.255.255.224",
    28: "255.255.255.240",
    29: "255.255.255.248",
    30: "255.255.255.252",
}
ROW_KEYS = [
    "name",
    "required_addresses",
    "prefix_length",
    "subnet_mask",
    "network_last_octet",
    "gateway_last_octet",
    "broadcast_last_octet",
]
INT_KEYS = [
    "required_addresses",
    "prefix_length",
    "network_last_octet",
    "gateway_last_octet",
    "broadcast_last_octet",
]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str):
    text = output.strip()
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (%s). Reply with one JSON object only." % str(exc)[:60]


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if _is_int(a) and _is_int(b):
        return a == b
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) < 1e-9
    return False


def _validate(data: Any, input_text: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object with keys vlans and addresses_allocated."]
    if set(data) != {"vlans", "addresses_allocated"}:
        return ["FIX: Top-level keys must be exactly vlans and addresses_allocated."]
    vl = data["vlans"]
    if not isinstance(vl, list) or not vl:
        return ["FIX: vlans must be a non-empty list."]
    if not _is_int(data["addresses_allocated"]):
        fixes.append("FIX: addresses_allocated must be an integer.")
    good = True
    for i, r in enumerate(vl):
        tag = "vlans[%d]" % i
        if not isinstance(r, dict) or set(r) != set(ROW_KEYS):
            fixes.append("FIX: %s must be an object with exactly the keys %s." % (tag, ", ".join(ROW_KEYS)))
            good = False
            continue
        if not isinstance(r["name"], str):
            fixes.append("FIX: %s name must be a string." % tag)
            good = False
        elif r["name"] not in input_text:
            fixes.append("FIX: %s name '%s' is not in the work order; copy VLAN names exactly." % (tag, r["name"]))
            good = False
        for k in INT_KEYS:
            if not _is_int(r[k]):
                fixes.append("FIX: %s %s must be an integer number." % (tag, k))
                good = False
        if not isinstance(r["subnet_mask"], str):
            fixes.append("FIX: %s subnet_mask must be a string." % tag)
            good = False
        if good and r["prefix_length"] not in MASKS:
            fixes.append("FIX: %s prefix_length must be 24 to 30." % tag)
            good = False
    if not good or fixes:
        return fixes
    sizes = []
    for i, r in enumerate(vl):
        tag = "vlans[%d] (%s)" % (i, r["name"])
        size = 1 << (32 - r["prefix_length"])
        sizes.append(size)
        if r["subnet_mask"] != MASKS[r["prefix_length"]]:
            fixes.append("FIX: %s subnet_mask %s does not match /%d; use %s." % (tag, r["subnet_mask"], r["prefix_length"], MASKS[r["prefix_length"]]))
        req = r["required_addresses"]
        if req < 2 or req > size - 2:
            fixes.append("FIX: %s required_addresses %d does not fit a /%d (usable %d)." % (tag, req, r["prefix_length"], size - 2))
        elif size > 4 and size // 2 - 2 >= req:
            fixes.append("FIX: %s block is too big; a smaller prefix fits %d addresses." % (tag, req))
        if r["network_last_octet"] % size != 0:
            fixes.append("FIX: %s network_last_octet must be a multiple of block size %d." % (tag, size))
        if r["gateway_last_octet"] != r["network_last_octet"] + 1:
            fixes.append("FIX: %s gateway_last_octet must be network + 1." % tag)
        if r["broadcast_last_octet"] != r["network_last_octet"] + size - 1:
            fixes.append("FIX: %s broadcast_last_octet must be network + %d." % (tag, size - 1))
    order = sorted(range(len(vl)), key=lambda i: (-sizes[i], i))
    cur = 0
    for i in order:
        if vl[i]["network_last_octet"] != cur:
            fixes.append("FIX: vlans[%d] (%s) network_last_octet should be %d: place largest blocks first from 0, ties in work-order order." % (i, vl[i]["name"], cur))
        cur += sizes[i]
    if data["addresses_allocated"] != cur:
        fixes.append("FIX: addresses_allocated should be the sum of block sizes = %d." % cur)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    return _validate(data, text)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data, err = _parse(output)
    if err:
        return [err]
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    if not _same(data, expected):
        return ["FAIL: Answer does not match the expected subnet plan."]
    return []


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
