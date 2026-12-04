#!/usr/bin/env python3
"""Two-layer checker for s0339 (network device provisioning plan)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PROFILES = ["wan_edge", "lan_core", "lan_access", "shared_hub", "wlan_ctrl", "tdm_mux"]
CHECKS = ["apply_config", "ping_test", "loopback_test", "link_light_test"]
TOP_KEYS = {"site_name", "devices", "managed_devices", "total_access_ports"}
DEV_KEYS = {"hostname", "profile", "check", "mgmt_host", "access_ports"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: str):
    text = output.strip()
    m = re.match(r"^```[A-Za-z]*\s*\n(.*?)\n?```\s*$", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (%s). Print only one JSON object." % str(exc)[:60]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    keys = set(obj.keys())
    for k in sorted(TOP_KEYS - keys):
        fixes.append("FIX: Missing key '%s'." % k)
    for k in sorted(keys - TOP_KEYS):
        fixes.append("FIX: Remove unknown key '%s'." % k)
    if fixes:
        return fixes

    if not isinstance(obj["site_name"], str):
        fixes.append("FIX: site_name must be a string.")
    elif obj["site_name"] not in text:
        fixes.append("FIX: site_name '%s' is not written like that in the input; copy it exactly." % obj["site_name"])
    for k in ("managed_devices", "total_access_ports"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: %s must be a whole number (not in quotes), 0 or more." % k)
    devs = obj["devices"]
    if not isinstance(devs, list) or not devs:
        fixes.append("FIX: devices must be a non-empty list, one record per device.")
        return fixes

    ok_types = True
    for i, d in enumerate(devs, 1):
        if not isinstance(d, dict):
            fixes.append("FIX: device %d must be an object." % i)
            ok_types = False
            continue
        dk = set(d.keys())
        for k in sorted(DEV_KEYS - dk):
            fixes.append("FIX: device %d is missing key '%s'." % (i, k))
        for k in sorted(dk - DEV_KEYS):
            fixes.append("FIX: device %d has unknown key '%s'." % (i, k))
        if dk != DEV_KEYS:
            ok_types = False
            continue
        if not isinstance(d["hostname"], str) or d["hostname"] not in text:
            fixes.append("FIX: device %d hostname %r is not written like that in the input; copy it exactly." % (i, d["hostname"]))
        if d["profile"] not in PROFILES:
            fixes.append("FIX: device %d profile must be one of %s." % (i, ", ".join(PROFILES)))
            ok_types = False
        if d["check"] not in CHECKS:
            fixes.append("FIX: device %d check must be one of %s." % (i, ", ".join(CHECKS)))
            ok_types = False
        if not _is_int(d["mgmt_host"]) or d["mgmt_host"] < 0 or d["mgmt_host"] > 254:
            fixes.append("FIX: device %d mgmt_host must be a whole number 0-254 (not in quotes)." % i)
            ok_types = False
        if not _is_int(d["access_ports"]) or d["access_ports"] < 0:
            fixes.append("FIX: device %d access_ports must be a whole number 0 or more (ports minus uplink)." % i)
            ok_types = False
    if fixes or not ok_types:
        return fixes

    prev = None
    managed = 0
    total = 0
    for i, d in enumerate(devs, 1):
        is_hub = d["profile"] == "shared_hub"
        if is_hub:
            if d["mgmt_host"] != 0:
                fixes.append("FIX: device %d is a hub: mgmt_host must be 0." % i)
        else:
            managed += 1
            if d["mgmt_host"] == 0:
                fixes.append("FIX: device %d is not a hub, so it needs a management host number above 0." % i)
            elif prev is not None and d["mgmt_host"] != prev + 1:
                fixes.append("FIX: device %d mgmt_host should be %d (one more than the previous managed device; hubs do not use a number)." % (i, prev + 1))
            if d["mgmt_host"] != 0:
                prev = int(d["mgmt_host"])
        allowed = {
            "shared_hub": ("apply_config", "link_light_test"),
            "tdm_mux": ("apply_config", "loopback_test"),
        }.get(d["profile"], ("apply_config", "ping_test"))
        if d["check"] not in allowed:
            fixes.append("FIX: device %d check '%s' does not fit profile '%s'; allowed: %s." % (i, d["check"], d["profile"], ", ".join(allowed)))
        total += int(d["access_ports"])
    if obj["managed_devices"] != managed:
        fixes.append("FIX: managed_devices should be %d (devices that are not hubs)." % managed)
    if obj["total_access_ports"] != total:
        fixes.append("FIX: total_access_ports should be %d (sum of the access_ports values)." % total)
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: %s should be an object." % path)
            return
        if set(exp) != set(got):
            out.append("FAIL: %s keys differ from expected." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), out)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            out.append("FAIL: %s wrong." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append("FAIL: %s expected %d." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: %s expected %r." % (path, exp))
    else:
        if got != exp:
            out.append("FAIL: %s wrong." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output) if isinstance(output, str) else (None, "FAIL: no output")
    if err:
        return errors or [err]
    _cmp(case["expected"], obj, "answer", errors)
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
