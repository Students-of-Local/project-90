#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

CAUSE_ENUM = ["mechanical", "electrical", "sensor", "material_feed", "operator", "unknown"]
STATUS_ENUM = ["open", "monitoring", "closed"]
DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _strip_fence(text: str) -> str:
    s = text.strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            s = "\n".join(lines[1:-1]).strip()
    return s


def _parse(text: str):
    try:
        return json.loads(_strip_fence(text)), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON: {exc}"


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != {"records"}:
        fixes.append("FIX: Output object must have only key records.")
    recs = obj.get("records")
    if not isinstance(recs, list):
        fixes.append("FIX: records must be an array.")
        return fixes
    req = {"work_order", "machine_id", "line", "reported_at", "symptom", "cause_category", "downtime_min", "action_taken", "status"}
    for i, rec in enumerate(recs):
        p = f"records[{i}]"
        if not isinstance(rec, dict):
            fixes.append(f"FIX: {p} must be an object.")
            continue
        if set(rec.keys()) != req:
            fixes.append(f"FIX: {p} keys must be exactly {sorted(req)}.")
        for k in ["work_order", "machine_id", "line", "symptom", "action_taken"]:
            if k in rec and not isinstance(rec[k], str):
                fixes.append(f"FIX: {p}.{k} must be a string.")
        if "reported_at" in rec:
            if not isinstance(rec["reported_at"], str) or not DT_RE.match(rec["reported_at"]):
                fixes.append(f"FIX: {p}.reported_at must be date-time YYYY-MM-DDTHH:MM:SSZ.")
        if "cause_category" in rec and rec["cause_category"] not in CAUSE_ENUM:
            fixes.append(f"FIX: {p}.cause_category must be one of {CAUSE_ENUM}.")
        if "status" in rec and rec["status"] not in STATUS_ENUM:
            fixes.append(f"FIX: {p}.status must be one of {STATUS_ENUM}.")
        if "downtime_min" in rec and not _is_int(rec["downtime_min"]):
            fixes.append(f"FIX: {p}.downtime_min must be an integer.")
    return fixes


def _deep_equal(exp: Any, cand: Any, path: str = "") -> str | None:
    if _is_int(exp):
        if not (_is_int(cand) or (isinstance(cand, float) and cand.is_integer())):
            return f"FAIL: {path} type mismatch."
        return None
    if isinstance(exp, float):
        if not _is_num(cand):
            return f"FAIL: {path} type mismatch."
        if abs(float(exp) - float(cand)) > 1e-9:
            return f"FAIL: {path} value mismatch."
        return None
    if isinstance(exp, str):
        if not isinstance(cand, str):
            return f"FAIL: {path} type mismatch."
        if exp != cand:
            return f"FAIL: {path} value mismatch."
        return None
    if isinstance(exp, list):
        if not isinstance(cand, list):
            return f"FAIL: {path} type mismatch."
        if len(exp) != len(cand):
            return f"FAIL: {path} length mismatch."
        for i, (a, b) in enumerate(zip(exp, cand)):
            e = _deep_equal(a, b, f"{path}[{i}]")
            if e:
                return e
        return None
    if isinstance(exp, dict):
        if not isinstance(cand, dict):
            return f"FAIL: {path} type mismatch."
        if set(exp.keys()) != set(cand.keys()):
            return f"FAIL: {path} keys mismatch."
        for k in exp:
            e = _deep_equal(exp[k], cand[k], f"{path}.{k}" if path else k)
            if e:
                return e
        return None
    if exp is None:
        if cand is not None:
            return f"FAIL: {path} value mismatch."
        return None
    return f"FAIL: {path} unsupported expected type."


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err:
        return errors
    exp = case.get("expected")
    e = _deep_equal(exp, obj)
    if e:
        errors.append(e)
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
