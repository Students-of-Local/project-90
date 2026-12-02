#!/usr/bin/env python3
"""Two-layer checker for s0339 (LAN device subnet parameter plan).

Layer 1 (runtime): shape, enums, internal consistency, and consistency with
facts that can be read unambiguously from the input text.
Layer 2 (grade): runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DEVICES = ["router", "switch", "hub", "controller", "multiplexer"]
MODES = ["installation", "testing"]
FITS = ["fits", "too_small"]
KEYS = ["device", "mode", "mask", "network", "broadcast", "first_host", "last_host", "usable_hosts", "fits"]
OCT = ["mask", "network", "broadcast", "first_host", "last_host"]


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _num(octs: list) -> int:
    n = 0
    for o in octs:
        n = n * 256 + o
    return n


def _octets(n: int) -> list:
    return [(n >> 24) & 255, (n >> 16) & 255, (n >> 8) & 255, n & 255]


def _compute(addr: list, p: int) -> dict:
    size = 2 ** (32 - p)
    mask_n = (0xFFFFFFFF << (32 - p)) & 0xFFFFFFFF
    net = _num(addr) & mask_n
    bc = net + size - 1
    return {
        "mask": _octets(mask_n),
        "network": _octets(net),
        "broadcast": _octets(bc),
        "first_host": _octets(net + 1),
        "last_host": _octets(bc - 1),
        "usable_hosts": size - 2,
    }


def _shape(v: Any) -> list:
    if not isinstance(v, dict):
        return ["FIX: Answer must be one JSON object."]
    fixes = []
    for k in KEYS:
        if k not in v:
            fixes.append('FIX: Missing key "%s".' % k)
    for k in v:
        if k not in KEYS:
            fixes.append('FIX: Remove unknown key "%s".' % k)
    if fixes:
        return fixes
    if v["device"] not in DEVICES or not isinstance(v["device"], str):
        fixes.append("FIX: device must be one of router, switch, hub, controller, multiplexer.")
    if v["mode"] not in MODES or not isinstance(v["mode"], str):
        fixes.append("FIX: mode must be installation or testing.")
    if v["fits"] not in FITS or not isinstance(v["fits"], str):
        fixes.append('FIX: fits must be "fits" or "too_small".')
    if not _is_int(v["usable_hosts"]):
        fixes.append("FIX: usable_hosts must be a whole number, not text.")
    for k in OCT:
        a = v[k]
        ok = isinstance(a, list) and len(a) == 4 and all(_is_int(o) and 0 <= o <= 255 for o in a)
        if not ok:
            fixes.append('FIX: "%s" must be a list of 4 whole numbers from 0 to 255.' % k)
    return fixes


def _consistency(v: dict) -> list:
    fixes = []
    m = _num(v["mask"])
    bits = bin(m)[2:].zfill(32)
    if not re.fullmatch(r"1*0*", bits):
        return ["FIX: mask is not a valid subnet mask (ones then zeros)."]
    p = bits.count("1")
    if p < 8 or p > 30:
        return ["FIX: mask prefix must be between 8 and 30."]
    net = _num(v["network"])
    bc = _num(v["broadcast"])
    size = 2 ** (32 - p)
    if net & m != net:
        fixes.append("FIX: network is not a multiple of the block size; round the interesting octet down.")
    if bc != net + size - 1:
        fixes.append("FIX: broadcast must be network + block - 1 in the interesting octet, 255 after it.")
    if _num(v["first_host"]) != net + 1:
        fixes.append("FIX: first_host must be network with last octet + 1.")
    if _num(v["last_host"]) != bc - 1:
        fixes.append("FIX: last_host must be broadcast with last octet - 1.")
    if v["usable_hosts"] != size - 2:
        fixes.append("FIX: usable_hosts must be 2^(32-prefix) - 2 (%d for /%d)." % (size - 2, p))
    return fixes


def _input_facts(case_input: Any) -> dict:
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    out: dict = {}
    addrs = set()
    for m in re.finditer(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?!\d)(?!\.\d)", text):
        parts = [int(x) for x in m.group(1).split(".")]
        if all(0 <= x <= 255 for x in parts):
            addrs.add(tuple(parts))
    if len(addrs) == 1:
        out["addr"] = list(next(iter(addrs)))
    prefs = set()
    for m in re.finditer(r"/(\d{1,2})(?!\d)", text):
        prefs.add(int(m.group(1)))
    for m in re.finditer(r"prefix(?:\s+length)?(?:\s+of|\s+is)?\s*[:=]?\s*/?(\d{1,2})(?!\d)", text, re.I):
        prefs.add(int(m.group(1)))
    prefs = {x for x in prefs if 8 <= x <= 30}
    if len(prefs) == 1:
        out["prefix"] = next(iter(prefs))
    hosts = set()
    for m in re.finditer(r"(\d[\d,]*)\s+(?:usable\s+|host\s+)?hosts?\b", text, re.I):
        s = m.group(1).replace(",", "")
        if s.isdigit():
            hosts.add(int(s))
    for m in re.finditer(r"hosts?\s*(?:needed|required)?\s*[:=]\s*(\d[\d,]*)", text, re.I):
        s = m.group(1).replace(",", "")
        if s.isdigit():
            hosts.add(int(s))
    if len(hosts) == 1:
        out["hosts"] = next(iter(hosts))
    low = text.lower()
    devs = [d for d in DEVICES if re.search(r"\b%s\b" % d, low)]
    if len(devs) == 1:
        out["device"] = devs[0]
    inst = re.search(r"\binstall(?:ation|ing)?\b", low) is not None
    test = re.search(r"\btest(?:ing)?\b", low) is not None
    if inst and not test:
        out["mode"] = "installation"
    elif test and not inst:
        out["mode"] = "testing"
    return out


def check_runtime(case_input: Any, output: str) -> list:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        v = json.loads(output)
    except Exception:
        return ["FIX: Output must be exactly one JSON object, with no ``` fences and no extra text."]
    fixes = _shape(v)
    if fixes:
        return fixes
    fixes = _consistency(v)
    f = _input_facts(case_input)
    if "device" in f and v["device"] != f["device"]:
        fixes.append('FIX: device should be "%s" as stated in the input.' % f["device"])
    if "mode" in f and v["mode"] != f["mode"]:
        fixes.append('FIX: mode should be "%s" as stated in the input.' % f["mode"])
    if "addr" in f and "prefix" in f:
        exp = _compute(f["addr"], f["prefix"])
        for k in OCT + ["usable_hosts"]:
            if v[k] != exp[k]:
                fixes.append('FIX: "%s" does not match address %s with prefix /%d; recompute it.'
                             % (k, ".".join(map(str, f["addr"])), f["prefix"]))
    if "hosts" in f:
        want = "fits" if v["usable_hosts"] >= f["hosts"] else "too_small"
        if v["fits"] != want:
            fixes.append('FIX: fits should be "%s" (usable_hosts %d vs %d needed).' % (want, v["usable_hosts"], f["hosts"]))
    return fixes


def _eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, dict):
        return isinstance(b, dict) and set(a) == set(b) and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, str):
        return isinstance(b, str) and a == b
    if _is_int(a):
        return _is_int(b) and a == b
    if isinstance(a, float):
        return isinstance(b, float) and abs(a - b) < 1e-9
    return False


def check_grade(case: dict, output: str) -> list:
    errors = list(check_runtime(case["input"], output))
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    try:
        got = json.loads(output)
    except Exception:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    if not _eq(expected, got):
        if isinstance(expected, dict) and isinstance(got, dict):
            for k in expected:
                if k not in got:
                    errors.append('FAIL: missing "%s".' % k)
                elif not _eq(expected[k], got[k]):
                    errors.append('FAIL: "%s" differs from expected.' % k)
            for k in got:
                if k not in expected:
                    errors.append('FAIL: unexpected key "%s".' % k)
        else:
            errors.append("FAIL: answer differs from expected.")
        if not errors:
            errors.append("FAIL: answer differs from expected.")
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
