#!/usr/bin/env python3
"""Two-layer checker for s0339 (subnet plan for LAN/WAN installation or test)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

MODES = {"routed", "access", "shared", "trunk"}
STATUS = {"allocated", "no_space"}
TOP_KEYS = {"site", "segments", "addresses_used", "addresses_free"}
SEG_KEYS = {"name", "vlan_id", "device", "interface_mode", "prefix", "network",
            "gateway", "broadcast", "usable_hosts", "status"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "Output is empty."
    if s.startswith("```") and s.endswith("```") and len(s) > 6:
        lines = s.split("\n")
        s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "Output is not a single valid JSON object (no fences, no extra words)."


def _oct(v: Any):
    if not isinstance(v, list) or len(v) != 4:
        return None
    for x in v:
        if not _is_int(x) or x < 0 or x > 255:
            return None
    a, b, c, d = [int(x) for x in v]
    return (a << 24) | (b << 16) | (c << 8) | d


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return ["FIX: " + err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly site, segments, addresses_used, addresses_free.")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["site"], str):
        fixes.append("FIX: site must be a string.")
    elif obj["site"] not in text:
        fixes.append("FIX: site must be copied exactly from the work order.")
    for k in ("addresses_used", "addresses_free"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: %s must be a non-negative whole number." % k)
    segs = obj["segments"]
    if not isinstance(segs, list) or not segs:
        fixes.append("FIX: segments must be a non-empty list.")
        return fixes
    used = 0
    blocks = []
    for i, s in enumerate(segs):
        tag = "segment %d" % (i + 1)
        if not isinstance(s, dict) or set(s.keys()) != SEG_KEYS:
            fixes.append("FIX: %s must have exactly the keys name, vlan_id, device, interface_mode, prefix, network, gateway, broadcast, usable_hosts, status." % tag)
            continue
        for k in ("name", "device"):
            if not isinstance(s[k], str):
                fixes.append("FIX: %s %s must be a string." % (tag, k))
            elif s[k] not in text:
                fixes.append("FIX: %s %s must be copied exactly from the work order." % (tag, k))
        for k in ("vlan_id", "prefix", "usable_hosts"):
            if not _is_int(s[k]):
                fixes.append("FIX: %s %s must be a whole number, not a string." % (tag, k))
        if s["interface_mode"] not in MODES:
            fixes.append("FIX: %s interface_mode must be routed, access, shared or trunk." % tag)
        if s["status"] not in STATUS:
            fixes.append("FIX: %s status must be allocated or no_space." % tag)
        net, gw, bc = _oct(s["network"]), _oct(s["gateway"]), _oct(s["broadcast"])
        if net is None or gw is None or bc is None:
            fixes.append("FIX: %s network, gateway, broadcast must each be 4 numbers 0-255." % tag)
            continue
        if not _is_int(s["prefix"]) or not (1 <= s["prefix"] <= 30):
            fixes.append("FIX: %s prefix must be between 1 and 30." % tag)
            continue
        size = 1 << (32 - int(s["prefix"]))
        if _is_int(s["usable_hosts"]) and int(s["usable_hosts"]) != size - 2:
            fixes.append("FIX: %s usable_hosts must be block size - 2 = %d." % (tag, size - 2))
        if s["status"] == "allocated":
            if net % size != 0:
                fixes.append("FIX: %s network is not aligned to its /%d block." % (tag, s["prefix"]))
            if gw != net + 1:
                fixes.append("FIX: %s gateway must be network + 1." % tag)
            if bc != net + size - 1:
                fixes.append("FIX: %s broadcast must be network + block size - 1." % tag)
            blocks.append((net, net + size, tag))
            used += size
        elif s["status"] == "no_space":
            if net or gw or bc:
                fixes.append("FIX: %s is no_space so network, gateway, broadcast must be [0,0,0,0]." % tag)
    blocks.sort()
    for a, b in zip(blocks, blocks[1:]):
        if b[0] < a[1]:
            fixes.append("FIX: %s and %s overlap." % (a[2], b[2]))
    if _is_int(obj["addresses_used"]) and int(obj["addresses_used"]) != used and not fixes:
        fixes.append("FIX: addresses_used must be the sum of block sizes of allocated segments (%d)." % used)
    return fixes


def _eq(exp: Any, got: Any, path: str, diffs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            diffs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            diffs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            diffs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            diffs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            diffs.append("FAIL: %s expected a list of length %d." % (path, len(exp)))
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _eq(e, g, "%s[%d]" % (path, i), diffs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            diffs.append("FAIL: %s has wrong keys." % path)
        else:
            for k in exp:
                _eq(exp[k], got[k], path + "." + k, diffs)
    else:
        if exp != got:
            diffs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    obj, err = _parse(output)
    if err:
        return errors or ["FAIL: " + err]
    expected = case["expected"]
    if isinstance(expected, dict) and "segments" not in expected and isinstance(expected.get("answer"), dict):
        expected = expected["answer"]
    diffs: list[str] = []
    _eq(expected, obj, "answer", diffs)
    return errors + diffs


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
