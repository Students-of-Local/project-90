#!/usr/bin/env python3
"""Two-layer checker for s0342 (install runbook for network/security/firewall software)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

PACKAGES = ["msi", "deb", "rpm", "pkg"]
PREFLIGHT = ["ready", "unsupported_os", "low_disk", "low_ram"]
STEPS = ["export_current_rules", "verify_checksum", "remove_old_version", "run_installer",
         "reboot_host", "open_firewall_ports", "start_service", "verify_service", "hold_and_escalate"]
RULES = ["allow_inbound", "allow_outbound", "leave_closed"]
PROTOS = ["tcp", "udp"]
TOP = {"software", "version", "firewall_rules", "hosts", "hosts_ready", "hosts_blocked"}


def _isint(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and math.isfinite(x) and x == int(x)


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    if s.startswith("```"):
        return None, ["FIX: Do not wrap the answer in ``` fences. Reply with the bare JSON object only."]
    try:
        obj = json.loads(s)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top level must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    keys = set(obj.keys())
    if keys != TOP:
        missing = sorted(TOP - keys)
        extra = sorted(keys - TOP)
        if missing:
            fixes.append("FIX: Missing keys: " + ", ".join(missing))
        if extra:
            fixes.append("FIX: Remove unknown keys: " + ", ".join(extra))
        return fixes
    for k in ("software", "version"):
        if not isinstance(obj[k], str):
            fixes.append("FIX: %s must be a string." % k)
        elif obj[k] not in text:
            fixes.append("FIX: %s '%s' is not written in the input; copy it exactly." % (k, obj[k]))
    rules = obj["firewall_rules"]
    if not isinstance(rules, list):
        fixes.append("FIX: firewall_rules must be a list.")
    else:
        for i, r in enumerate(rules):
            if not isinstance(r, dict) or set(r.keys()) != {"port", "protocol", "rule"}:
                fixes.append("FIX: firewall_rules[%d] needs exactly port, protocol, rule." % i)
                continue
            if not _isint(r["port"]):
                fixes.append("FIX: firewall_rules[%d].port must be an integer number, not text." % i)
            elif str(int(r["port"])) not in text:
                fixes.append("FIX: firewall_rules[%d].port %s is not in the input." % (i, r["port"]))
            if r["protocol"] not in PROTOS:
                fixes.append("FIX: firewall_rules[%d].protocol must be tcp or udp." % i)
            if r["rule"] not in RULES:
                fixes.append("FIX: firewall_rules[%d].rule must be one of %s." % (i, ", ".join(RULES)))
    hosts = obj["hosts"]
    n_ready = 0
    if not isinstance(hosts, list):
        fixes.append("FIX: hosts must be a list.")
        return fixes
    for i, h in enumerate(hosts):
        if not isinstance(h, dict) or set(h.keys()) != {"host", "package_type", "preflight", "steps"}:
            fixes.append("FIX: hosts[%d] needs exactly host, package_type, preflight, steps." % i)
            continue
        if not isinstance(h["host"], str) or h["host"] not in text:
            fixes.append("FIX: hosts[%d].host must be a host name copied exactly from the input." % i)
        if h["package_type"] not in PACKAGES:
            fixes.append("FIX: hosts[%d].package_type must be one of %s." % (i, ", ".join(PACKAGES)))
        if h["preflight"] not in PREFLIGHT:
            fixes.append("FIX: hosts[%d].preflight must be one of %s." % (i, ", ".join(PREFLIGHT)))
        st = h["steps"]
        if not isinstance(st, list) or not st or any(s not in STEPS for s in st):
            fixes.append("FIX: hosts[%d].steps must be a non-empty list using only: %s." % (i, ", ".join(STEPS)))
            continue
        if h["preflight"] == "ready":
            n_ready += 1
            if "run_installer" not in st or st[-1] != "verify_service":
                fixes.append("FIX: hosts[%d] is ready, so steps must include run_installer and end with verify_service." % i)
        elif h["preflight"] in PREFLIGHT and st != ["hold_and_escalate"]:
            fixes.append("FIX: hosts[%d] failed pre-install checks, so steps must be exactly [\"hold_and_escalate\"]." % i)
    if not _isint(obj["hosts_ready"]) or not _isint(obj["hosts_blocked"]):
        fixes.append("FIX: hosts_ready and hosts_blocked must be integers.")
    else:
        if int(obj["hosts_ready"]) != n_ready:
            fixes.append("FIX: hosts_ready must equal the number of hosts whose preflight is ready (%d)." % n_ready)
        if int(obj["hosts_blocked"]) != len(hosts) - n_ready:
            fixes.append("FIX: hosts_blocked must equal the number of hosts whose preflight is not ready (%d)." % (len(hosts) - n_ready))
    return fixes


def _cmp(got: Any, exp: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append("FAIL: %s is wrong (expected integer %d)." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s is wrong (expected %r)." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s is wrong (expected %r)." % (path, exp))
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
        for k in exp:
            if k in got:
                _cmp(got[k], exp[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append("FAIL: %s should be a list." % path)
            return
        if len(got) != len(exp):
            errs.append("FAIL: %s has %d items, expected %d." % (path, len(got), len(exp)))
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            _cmp(g, e, "%s[%d]" % (path, i), errs)
    else:
        if got != exp:
            errs.append("FAIL: %s is wrong." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case.get("expected")
    if isinstance(exp, dict) and set(exp.keys()) == {"answer"}:
        exp = exp["answer"]
    obj = json.loads(output.strip())
    errs: list[str] = []
    _cmp(obj, exp, "answer", errs)
    return errs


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
