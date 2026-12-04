#!/usr/bin/env python3
"""Two-layer checker for s0432 (solar closeout checklist)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CATALOG = [
    "DOC_AS_BUILT", "DOC_COMMISSION", "DOC_WARRANTY", "DOC_PTO_LETTER",
    "DOC_PTO_PENDING", "DOC_MONITORING", "DOC_HANDOFF", "INSP_PERMIT_ONSITE",
    "MOD_MATCH_PLANS", "MOD_TORQUE", "ROOF_ATTACH", "ROOF_FLASHING",
    "ROOF_TILE", "ROOF_SEAM_CLAMP", "ROOF_MEMBRANE", "FIRE_SETBACK",
    "GND_FOUNDATION", "GND_DRAINAGE", "CARPORT_STRUCT", "CARPORT_CLEARANCE",
    "WIRE_MGMT", "GROUNDING", "STRING_TEST", "BRANCH_CIRCUIT",
    "INVERTER_INSTALL", "RAPID_SHUTDOWN", "LABELS_PV", "AC_DISCONNECT",
    "METER_NET", "ZERO_EXPORT", "BATT_INSTALL", "BATT_DC_SETTINGS",
    "BATT_AC_BACKUP", "COMM_SLD_ARCFLASH", "LARGE_PROTECTION", "SITE_CLEANUP",
]
TYPES = ["internal_review", "jurisdiction_inspection"]
KEYS = ["project_name", "permit_number", "checklist_type", "sample_module_count",
        "circuit_test_count", "items", "item_count"]


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        lines = t.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with exactly one JSON object and nothing else."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in ("project_name", "permit_number"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append("FIX: " + k + " must be a non-empty string copied from the packet.")
        elif v not in text:
            fixes.append("FIX: " + k + " must be copied character for character from the packet.")
    if obj["checklist_type"] not in TYPES or not isinstance(obj["checklist_type"], str):
        fixes.append("FIX: checklist_type must be internal_review or jurisdiction_inspection.")
    for k in ("sample_module_count", "circuit_test_count", "item_count"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: " + k + " must be a plain whole number, not a string.")
    items = obj["items"]
    if not isinstance(items, list):
        fixes.append("FIX: items must be a list of item codes.")
        return fixes
    last = -1
    seen = set()
    for code in items:
        if not isinstance(code, str) or code not in CATALOG:
            fixes.append("FIX: Unknown item code " + json.dumps(code) + ". Use only codes from the table.")
            continue
        if code in seen:
            fixes.append("FIX: Item " + code + " is repeated. List each code once.")
        seen.add(code)
        idx = CATALOG.index(code)
        if idx < last:
            fixes.append("FIX: Item " + code + " is out of table order.")
        last = max(last, idx)
    if _is_int(obj["item_count"]) and obj["item_count"] != len(items):
        fixes.append("FIX: item_count must equal the number of items (" + str(len(items)) + ").")
    return fixes


def _cmp(exp: Any, act: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            out.append("FAIL: " + path + " differs from expected.")
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            out.append("FAIL: " + path + " differs from expected.")
    elif isinstance(exp, float):
        if isinstance(act, bool) or not isinstance(act, (int, float)) or abs(act - exp) > 1e-9:
            out.append("FAIL: " + path + " differs from expected.")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            out.append("FAIL: " + path + " differs from expected.")
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            out.append("FAIL: " + path + " list differs from expected.")
        else:
            for i, (e, a) in enumerate(zip(exp, act)):
                _cmp(e, a, path + "[" + str(i) + "]", out)
    elif isinstance(exp, dict):
        if not isinstance(act, dict) or set(act) != set(exp):
            out.append("FAIL: " + path + " keys differ from expected.")
        else:
            for k in exp:
                _cmp(exp[k], act[k], path + "." + k, out)
    else:
        if act != exp:
            out.append("FAIL: " + path + " differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    out: list[str] = []
    _cmp(expected, obj, "answer", out)
    return errors + out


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
