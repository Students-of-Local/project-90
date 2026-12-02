#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_REGEX = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])$", re.ASCII)
ALLOWED_ENVS = {"production", "staging", "disaster_recovery"}
ALLOWED_HA = {"active_passive", "active_active", "standalone"}
ALLOWED_CMDS = {"systemctl status service", "service --check-health", "healthcheck.sh --verify"}


def _parse_json(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    cleaned = output.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        data = json.loads(cleaned)
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON: {exc}"]
    if not isinstance(data, dict):
        return None, ["FIX: Root JSON value must be an object."]
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    data, parse_errs = _parse_json(output)
    if data is None:
        return parse_errs

    if set(data.keys()) != {"specification_document"}:
        fixes.append("FIX: Root object must contain exactly 'specification_document'.")
        return fixes

    doc = data["specification_document"]
    if not isinstance(doc, dict):
        return ["FIX: 'specification_document' must be an object."]

    req_doc_keys = {
        "system_name",
        "release_date",
        "environment",
        "hardware_requirements",
        "architecture_design",
        "installation_instructions",
    }
    if set(doc.keys()) != req_doc_keys:
        return [f"FIX: 'specification_document' keys must match {sorted(list(req_doc_keys))}."]

    if not isinstance(doc["system_name"], str):
        fixes.append("FIX: 'system_name' must be a string.")
    if not isinstance(doc["release_date"], str) or not DATE_REGEX.match(doc["release_date"]):
        fixes.append("FIX: 'release_date' must be YYYY-MM-DD.")
    if doc["environment"] not in ALLOWED_ENVS:
        fixes.append(f"FIX: 'environment' must be one of {sorted(list(ALLOWED_ENVS))}.")

    hw = doc["hardware_requirements"]
    if not isinstance(hw, dict) or set(hw.keys()) != {"cpu_cores", "memory_gb", "storage_gb"}:
        fixes.append("FIX: 'hardware_requirements' must have keys: cpu_cores, memory_gb, storage_gb.")
    else:
        for k in ["cpu_cores", "memory_gb", "storage_gb"]:
            if isinstance(hw[k], bool) or not isinstance(hw[k], int) or hw[k] < 1:
                fixes.append(f"FIX: hardware_requirements.{k} must be an integer >= 1.")

    arch = doc["architecture_design"]
    if not isinstance(arch, dict) or set(arch.keys()) != {"high_availability_mode", "service_port", "backup_retention_days"}:
        fixes.append("FIX: 'architecture_design' must have keys: high_availability_mode, service_port, backup_retention_days.")
    else:
        if arch["high_availability_mode"] not in ALLOWED_HA:
            fixes.append(f"FIX: 'high_availability_mode' must be one of {sorted(list(ALLOWED_HA))}.")
        sp = arch["service_port"]
        if isinstance(sp, bool) or not isinstance(sp, int) or sp < 1 or sp > 65535:
            fixes.append("FIX: 'service_port' must be an integer between 1 and 65535.")
        br = arch["backup_retention_days"]
        if isinstance(br, bool) or not isinstance(br, int) or br < 1:
            fixes.append("FIX: 'backup_retention_days' must be an integer >= 1.")

    inst = doc["installation_instructions"]
    if not isinstance(inst, dict) or set(inst.keys()) != {"package_name", "verification_command"}:
        fixes.append("FIX: 'installation_instructions' must have keys: package_name, verification_command.")
    else:
        if not isinstance(inst["package_name"], str):
            fixes.append("FIX: 'package_name' must be a string.")
        if inst["verification_command"] not in ALLOWED_CMDS:
            fixes.append(f"FIX: 'verification_command' must be one of {sorted(list(ALLOWED_CMDS))}.")

    return fixes


def _compare_exact(expected: Any, actual: Any, path: str) -> list[str]:
    errors: list[str] = []
    if type(expected) is not type(actual):
        return [f"FAIL: Type mismatch at {path}: expected {type(expected).__name__}, got {type(actual).__name__}"]

    if isinstance(expected, dict):
        if set(expected.keys()) != set(actual.keys()):
            return [f"FAIL: Keys mismatch at {path}: expected {sorted(expected.keys())}, got {sorted(actual.keys())}"]
        for k in expected:
            errors.extend(_compare_exact(expected[k], actual[k], f"{path}.{k}"))
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            return [f"FAIL: List length mismatch at {path}: expected {len(expected)}, got {len(actual)}"]
        for i, (exp_item, act_item) in enumerate(zip(expected, actual)):
            errors.extend(_compare_exact(exp_item, act_item, f"{path}[{i}]"))
    elif isinstance(expected, float):
        if abs(expected - actual) > 1e-6:
            errors.append(f"FAIL: Value mismatch at {path}: expected {expected}, got {actual}")
    else:
        if expected != actual:
            errors.append(f"FAIL: Value mismatch at {path}: expected {expected!r}, got {actual!r}")
    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    data, _ = _parse_json(output)
    expected = case.get("expected")
    if expected is not None:
        errors.extend(_compare_exact(expected, data, "$"))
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
