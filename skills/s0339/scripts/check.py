#!/usr/bin/env python3
"""Two-layer checker for s0339 (network segment parameter sheet)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

STEPS = {
    ("installation", "router"): "set_interface_ip_and_routes",
    ("installation", "switch"): "create_vlan_and_assign_ports",
    ("installation", "hub"): "connect_cables_and_power",
    ("installation", "controller"): "set_management_ip_and_uplink",
    ("installation", "multiplexer"): "map_channels_and_clock",
    ("testing", "router"): "ping_and_traceroute",
    ("testing", "switch"): "check_port_link_and_vlan",
    ("testing", "hub"): "check_link_lights",
    ("testing", "controller"): "check_management_reachability",
    ("testing", "multiplexer"): "run_channel_loopback",
}
TOP_KEYS = ["site", "purpose", "segments"]
SEG_KEYS = ["segment_name", "device_type", "link_scope", "vlan_id", "prefix_length",
            "subnet_mask_last_octet", "usable_hosts", "spare_hosts", "step"]
DEVICES = ["router", "switch", "hub", "controller", "multiplexer"]
SCOPES = ["LAN", "WAN"]
PURPOSES = ["installation", "testing"]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str):
    t = output.strip()
    if not t:
        return None, "FIX: Output is empty."
    if t.startswith("```"):
        lines = t.split("\n")[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t), None
    except Exception:
        return None, "FIX: Output must be a single JSON object with no extra text before or after it."


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if sorted(data.keys()) != sorted(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly site, purpose, segments."]
    text = _input_text(case_input)
    nums = set(int(m) for m in re.findall(r"\d+", text))
    if not isinstance(data["site"], str) or data["site"] not in text:
        fixes.append("FIX: site must be the site name copied exactly from the input.")
    if data["purpose"] not in PURPOSES or not isinstance(data["purpose"], str):
        fixes.append("FIX: purpose must be installation or testing.")
    segs = data["segments"]
    if not isinstance(segs, list) or not segs:
        fixes.append("FIX: segments must be a non-empty list.")
        return fixes
    for i, s in enumerate(segs):
        tag = f"segments[{i}]"
        if not isinstance(s, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        if sorted(s.keys()) != sorted(SEG_KEYS):
            fixes.append(f"FIX: {tag} must have exactly the keys {', '.join(SEG_KEYS)}.")
            continue
        if not isinstance(s["segment_name"], str) or s["segment_name"] not in text:
            fixes.append(f"FIX: {tag}.segment_name must be copied exactly from the input.")
        if not isinstance(s["device_type"], str) or s["device_type"] not in DEVICES:
            fixes.append(f"FIX: {tag}.device_type must be one of {', '.join(DEVICES)}.")
        if not isinstance(s["link_scope"], str) or s["link_scope"] not in SCOPES:
            fixes.append(f"FIX: {tag}.link_scope must be LAN or WAN.")
        ints_ok = True
        for k in SEG_KEYS[3:8]:
            if not _is_int(s[k]):
                fixes.append(f"FIX: {tag}.{k} must be a plain integer.")
                ints_ok = False
        if not isinstance(s["step"], str):
            fixes.append(f"FIX: {tag}.step must be a string.")
        if not ints_ok:
            continue
        if s["vlan_id"] not in nums:
            fixes.append(f"FIX: {tag}.vlan_id {s['vlan_id']} does not appear in the input.")
        p = s["prefix_length"]
        if p < 24 or p > 30:
            fixes.append(f"FIX: {tag}.prefix_length must be between 24 and 30.")
            continue
        block = 2 ** (32 - p)
        if s["usable_hosts"] != block - 2:
            fixes.append(f"FIX: {tag}.usable_hosts must be {block - 2} for /{p}.")
        want_mask = 256 - block if block < 256 else 0
        if s["subnet_mask_last_octet"] != want_mask:
            fixes.append(f"FIX: {tag}.subnet_mask_last_octet must be {want_mask} for /{p}.")
        hosts = block - 2 - s["spare_hosts"]
        if s["spare_hosts"] < 0 or hosts < 1:
            fixes.append(f"FIX: {tag}.spare_hosts is impossible (usable_hosts minus hosts needed, never negative).")
            continue
        if hosts not in nums:
            fixes.append(f"FIX: {tag}: hosts needed implied by spare_hosts ({hosts}) is not in the input; recompute spare_hosts.")
        if block > 4 and hosts + 2 <= block // 2:
            fixes.append(f"FIX: {tag}: /{p} is too big for {hosts} hosts; use a longer prefix from the table.")
        if hosts > block - 2:
            fixes.append(f"FIX: {tag}: /{p} is too small for {hosts} hosts.")
        if data["purpose"] in PURPOSES and s["device_type"] in DEVICES:
            want = STEPS[(data["purpose"], s["device_type"])]
            if s["step"] != want:
                fixes.append(f"FIX: {tag}.step must be {want} for {data['purpose']} of a {s['device_type']}.")
    return fixes


def _diff(a: Any, b: Any, path: str, out: list[str]) -> None:
    if isinstance(b, bool):
        if not (isinstance(a, bool) and a == b):
            out.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, int):
        if not (_is_int(a) and a == b):
            out.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            out.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, str):
        if not (isinstance(a, str) and a == b):
            out.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            out.append(f"FAIL: {path} should be a list of {len(b)} items.")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                _diff(x, y, f"{path}[{i}]", out)
    elif isinstance(b, dict):
        if not isinstance(a, dict) or sorted(a.keys()) != sorted(b.keys()):
            out.append(f"FAIL: {path} has the wrong keys.")
        else:
            for k in b:
                _diff(a[k], b[k], f"{path}.{k}", out)
    else:
        if a != b:
            out.append(f"FAIL: {path} should be {b!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    data, err = _parse(output)
    if err:
        return errors or [err]
    _diff(data, expected, "answer", errors)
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
