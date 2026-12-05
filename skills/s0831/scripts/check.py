#!/usr/bin/env python3
"""Two-layer checker for s0831 (echo measurements vs standard ranges)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TABLE = {
    "male": {
        "IVSd": (6, 10),
        "LVPWd": (6, 10),
        "LVIDd": (42, 58),
        "LVIDs": (25, 40),
        "LA diameter": (30, 40),
        "RV basal diameter": (25, 41),
    },
    "female": {
        "IVSd": (6, 9),
        "LVPWd": (6, 9),
        "LVIDd": (38, 52),
        "LVIDs": (22, 35),
        "LA diameter": (27, 38),
        "RV basal diameter": (25, 41),
    },
}
GROUP = {
    "IVSd": "wall",
    "LVPWd": "wall",
    "LVIDd": "chamber",
    "LVIDs": "chamber",
    "LA diameter": "chamber",
    "RV basal diameter": "chamber",
}
TOP_KEYS = {"study_id", "sex", "findings", "abnormal_count", "pattern"}
F_KEYS = {"structure", "group", "value_mm", "status"}
PATTERNS = {"all_normal", "wall_only", "chamber_only", "wall_and_chamber"}
TOL = 0.005


def _parse(output: Any):
    if isinstance(output, dict):
        return output, None
    if not isinstance(output, str):
        return None, "FIX: Output must be a JSON object."
    s = output.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", s, re.S)
    if m:
        s = m.group(1)
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object and nothing else."


def _isnum(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _isint(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and math.isfinite(x) and x == int(x)


def _status(sex: str, name: str, v: float) -> str:
    lo, hi = TABLE[sex][name]
    if v < lo - 1e-9:
        return "low"
    if v > hi + 1e-9:
        return "high"
    return "normal"


def _validate(obj: Any, case_input: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
        if extra:
            fixes.append("FIX: Remove keys: " + ", ".join(extra) + ".")
        return fixes
    text = case_input if isinstance(case_input, str) else None
    if not isinstance(obj["study_id"], str):
        fixes.append("FIX: study_id must be a string.")
    elif text is not None and obj["study_id"] not in text:
        fixes.append("FIX: study_id must be copied exactly from the report.")
    sex = obj["sex"]
    if sex not in ("male", "female") or not isinstance(sex, str):
        fixes.append("FIX: sex must be male or female (lowercase).")
        return fixes
    findings = obj["findings"]
    if not isinstance(findings, list) or not findings:
        fixes.append("FIX: findings must be a non-empty list, one entry per measurement line.")
        return fixes
    abnormal = 0
    wall_bad = False
    chamber_bad = False
    for i, f in enumerate(findings):
        tag = "findings[%d]" % i
        if not isinstance(f, dict) or set(f.keys()) != F_KEYS:
            fixes.append("FIX: %s must have exactly keys structure, group, value_mm, status." % tag)
            continue
        name = f["structure"]
        if not isinstance(name, str) or name not in TABLE[sex]:
            fixes.append("FIX: %s structure must be one of IVSd, LVPWd, LVIDd, LVIDs, LA diameter, RV basal diameter." % tag)
            continue
        if text is not None and name not in text:
            fixes.append("FIX: %s structure %s is not in the report." % (tag, name))
        if f["group"] != GROUP[name]:
            fixes.append("FIX: %s group for %s must be %s." % (tag, name, GROUP[name]))
        if not _isnum(f["value_mm"]):
            fixes.append("FIX: %s value_mm must be a number in mm (cm x 10)." % tag)
            continue
        if f["status"] not in ("low", "normal", "high"):
            fixes.append("FIX: %s status must be low, normal or high." % tag)
            continue
        want = _status(sex, name, float(f["value_mm"]))
        if f["status"] != want:
            lo, hi = TABLE[sex][name]
            fixes.append(
                "FIX: %s %s is %s mm; %s range is %d-%d (ends normal), so status must be %s."
                % (tag, name, f["value_mm"], sex, lo, hi, want)
            )
        if want != "normal":
            abnormal += 1
            if GROUP[name] == "wall":
                wall_bad = True
            else:
                chamber_bad = True
    if fixes:
        return fixes
    if not _isint(obj["abnormal_count"]) or obj["abnormal_count"] != abnormal:
        fixes.append("FIX: abnormal_count must be the number of low or high findings (%d)." % abnormal)
    if wall_bad and chamber_bad:
        pat = "wall_and_chamber"
    elif wall_bad:
        pat = "wall_only"
    elif chamber_bad:
        pat = "chamber_only"
    else:
        pat = "all_normal"
    if obj["pattern"] != pat:
        fixes.append("FIX: pattern must be %s." % pat)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    return _validate(obj, case_input)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err or not isinstance(obj, dict):
        return errors or ["FAIL: unparseable output."]
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: keys differ from expected.")
        return errors
    for k in ("study_id", "sex", "pattern"):
        if not isinstance(obj[k], str) or obj[k] != exp[k]:
            errors.append("FAIL: %s differs from expected." % k)
    if not _isint(obj["abnormal_count"]) or int(obj["abnormal_count"]) != exp["abnormal_count"]:
        errors.append("FAIL: abnormal_count differs from expected.")
    fl = obj["findings"]
    el = exp["findings"]
    if not isinstance(fl, list) or len(fl) != len(el):
        errors.append("FAIL: findings length differs from expected.")
        return errors
    for i, (a, b) in enumerate(zip(fl, el)):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            errors.append("FAIL: findings[%d] keys differ." % i)
            continue
        for k in ("structure", "group", "status"):
            if not isinstance(a[k], str) or a[k] != b[k]:
                errors.append("FAIL: findings[%d].%s differs from expected." % (i, k))
        if not _isnum(a["value_mm"]) or abs(float(a["value_mm"]) - float(b["value_mm"])) > TOL:
            errors.append("FAIL: findings[%d].value_mm differs from expected." % i)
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
