#!/usr/bin/env python3
"""Two-layer checker for s0221 (audit findings report).

Layer 1 (check_runtime): sees only the input text and the candidate output.
  It enforces shape, enums and internal consistency of the report. Its FIX lines
  name the rule that failed and never state the expected answer.
Layer 2 (check_grade): runtime checks plus comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

CAUSES = ["cutoff_error", "unrecorded_item", "misclassification", "valuation_error", "no_cause_noted"]
DIRECTIONS = ["overstated", "understated", "none"]
SEVERITIES = ["none", "trivial", "below_materiality", "material"]
RECS = ["no_action", "log_only", "propose_adjustment", "require_adjustment"]
CONCL = ["no_exceptions", "exceptions_noted", "adjustment_required"]
TOP_KEYS = ["client", "period_end", "findings", "finding_count", "material_count",
            "net_misstatement", "total_absolute_misstatement", "conclusion"]
F_KEYS = ["ref", "account", "cause", "difference", "direction", "severity", "recommendation"]
SEV_TO_REC = {"none": "no_action", "trivial": "log_only",
              "below_materiality": "propose_adjustment", "material": "require_adjustment"}
TOL = 0.005
GRADE_TOL = 0.0005


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _load(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception:
        return None, "FIX: Output must be exactly one JSON object, with no fences and no extra text."


def _shape(data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: The answer must be one JSON object."]
    for k in TOP_KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in data:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Key '{k}' is not allowed.")
    if fixes:
        return fixes
    for k in ("client", "period_end"):
        if not isinstance(data[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    for k in ("finding_count", "material_count"):
        if not _is_int(data[k]):
            fixes.append(f"FIX: '{k}' must be a whole JSON number.")
    for k in ("net_misstatement", "total_absolute_misstatement"):
        if not _is_num(data[k]):
            fixes.append(f"FIX: '{k}' must be a JSON number, not text.")
    if data["conclusion"] not in CONCL or not isinstance(data["conclusion"], str):
        fixes.append("FIX: 'conclusion' must be one of: " + ", ".join(CONCL) + ".")
    if not isinstance(data["findings"], list):
        fixes.append("FIX: 'findings' must be a list.")
        return fixes
    for i, f in enumerate(data["findings"]):
        tag = f"findings[{i}]"
        if not isinstance(f, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        for k in F_KEYS:
            if k not in f:
                fixes.append(f"FIX: {tag} is missing key '{k}'.")
        for k in f:
            if k not in F_KEYS:
                fixes.append(f"FIX: {tag} has a key '{k}' that is not allowed.")
        if any(k not in f for k in F_KEYS):
            continue
        for k in ("ref", "account"):
            if not isinstance(f[k], str):
                fixes.append(f"FIX: {tag}.{k} must be a string.")
        if not _is_num(f["difference"]):
            fixes.append(f"FIX: {tag}.difference must be a JSON number, not text.")
        for k, allowed in (("cause", CAUSES), ("direction", DIRECTIONS),
                           ("severity", SEVERITIES), ("recommendation", RECS)):
            if not isinstance(f[k], str) or f[k] not in allowed:
                fixes.append(f"FIX: {tag}.{k} must be one of: " + ", ".join(allowed) + ".")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data, err = _load(output)
    if err:
        return [err]
    fixes = _shape(data)
    if fixes:
        return fixes
    findings = data["findings"]
    if not findings:
        fixes.append("FIX: 'findings' needs one entry per workpaper row.")
        return fixes
    if isinstance(case_input, str):
        for k in ("client", "period_end"):
            if data[k] not in case_input:
                fixes.append(f"FIX: '{k}' must be copied exactly as written in the input.")
        for i, f in enumerate(findings):
            for k in ("ref", "account"):
                if f[k] not in case_input:
                    fixes.append(f"FIX: findings[{i}].{k} must be copied exactly as written in the input.")
    net = Decimal(0)
    total = Decimal(0)
    nonzero = 0
    material = 0
    for i, f in enumerate(findings):
        tag = f"findings[{i}]"
        diff = Decimal(str(f["difference"]))
        net += diff
        total += abs(diff)
        if diff != 0:
            nonzero += 1
        want_dir = "overstated" if diff > 0 else ("understated" if diff < 0 else "none")
        if f["direction"] != want_dir:
            fixes.append(f"FIX: {tag}.direction must follow the sign of its difference (positive overstated, negative understated, zero none).")
        if (f["severity"] == "none") != (diff == 0):
            fixes.append(f"FIX: {tag}.severity is 'none' only when its difference is exactly 0.")
        if f["recommendation"] != SEV_TO_REC[f["severity"]]:
            fixes.append(f"FIX: {tag}.recommendation does not match its severity (none->no_action, trivial->log_only, below_materiality->propose_adjustment, material->require_adjustment).")
        if f["severity"] == "material":
            material += 1
    if int(data["finding_count"]) != nonzero:
        fixes.append("FIX: finding_count must equal the number of findings whose difference is not 0.")
    if int(data["material_count"]) != material:
        fixes.append("FIX: material_count must equal the number of findings with severity material.")
    if abs(float(net) - float(data["net_misstatement"])) > TOL:
        fixes.append("FIX: net_misstatement must be the sum of all finding differences, signs kept.")
    if abs(float(total) - float(data["total_absolute_misstatement"])) > TOL:
        fixes.append("FIX: total_absolute_misstatement must be the sum of the differences with signs removed.")
    c = data["conclusion"]
    if (c == "no_exceptions") != (nonzero == 0):
        fixes.append("FIX: conclusion is no_exceptions only when no finding has a difference.")
    if material > 0 and c != "adjustment_required":
        fixes.append("FIX: conclusion must be adjustment_required when any finding is material.")
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append(f"FAIL: {path} has the wrong type.")
            return
        if set(exp.keys()) != set(act.keys()):
            errs.append(f"FAIL: {path} has the wrong set of keys.")
            return
        for k in exp:
            _cmp(exp[k], act[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append(f"FAIL: {path} has the wrong list length or type.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append(f"FAIL: {path} does not match.")
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            errs.append(f"FAIL: {path} does not match.")
    elif isinstance(exp, float):
        if not _is_num(act) or abs(float(act) - exp) > GRADE_TOL:
            errs.append(f"FAIL: {path} does not match.")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append(f"FAIL: {path} does not match.")
    else:
        if act != exp:
            errs.append(f"FAIL: {path} does not match.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    data = json.loads(output.strip())
    errs: list[str] = []
    _cmp(expected, data, "answer", errs)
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
