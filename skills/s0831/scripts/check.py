#!/usr/bin/env python3
"""Two-layer checker for s0831 (echo measurements vs reference standards)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = ("below_range", "within_range", "above_range")
KINDS = ("wall_thickness", "chamber_size")
OVERALL = ("all_within_range", "abnormal_found")


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except Exception:
        return str(case_input)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    if s.startswith("```"):
        return None, ["FIX: Do not wrap the answer in ``` fences. Reply with raw JSON only."]
    try:
        return json.loads(s), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Reply with one JSON object only, no extra words."]


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with findings, abnormal_count, overall."]
    want = {"findings", "abnormal_count", "overall"}
    for k in sorted(want - set(obj)):
        fixes.append(f"FIX: Missing key '{k}'.")
    for k in sorted(set(obj) - want):
        fixes.append(f"FIX: Remove unknown key '{k}'.")
    f = obj.get("findings")
    bad_rows = 0
    if "findings" in obj:
        if not isinstance(f, list) or not f:
            fixes.append("FIX: 'findings' must be a non-empty list, one object per measurement.")
        else:
            for i, row in enumerate(f):
                if not isinstance(row, dict) or set(row) != {"label", "kind", "status"}:
                    fixes.append(f"FIX: findings[{i}] must have exactly label, kind, status.")
                    bad_rows += 1
                    continue
                if not isinstance(row["label"], str):
                    fixes.append(f"FIX: findings[{i}].label must be a string.")
                    bad_rows += 1
                if row["kind"] not in KINDS:
                    fixes.append(f"FIX: findings[{i}].kind must be one of {list(KINDS)}.")
                    bad_rows += 1
                if row["status"] not in STATUSES:
                    fixes.append(f"FIX: findings[{i}].status must be one of {list(STATUSES)}.")
                    bad_rows += 1
    if "abnormal_count" in obj and not _is_int(obj["abnormal_count"]):
        fixes.append("FIX: 'abnormal_count' must be a whole number (not text).")
    if "overall" in obj and obj["overall"] not in OVERALL:
        fixes.append(f"FIX: 'overall' must be one of {list(OVERALL)}.")
    if fixes:
        return fixes
    n_abn = sum(1 for r in f if r["status"] != "within_range")
    if int(obj["abnormal_count"]) != n_abn:
        fixes.append(f"FIX: abnormal_count must equal the number of findings whose status is not within_range ({n_abn}).")
    want_overall = "abnormal_found" if n_abn else "all_within_range"
    if obj["overall"] != want_overall:
        fixes.append(f"FIX: overall must be '{want_overall}' for {n_abn} abnormal finding(s).")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    fixes = _structure(obj)
    if fixes:
        return fixes
    text = _text(case_input)
    for i, row in enumerate(obj["findings"]):
        if row["label"] not in text:
            fixes.append(f"FIX: findings[{i}].label '{row['label']}' is not copied exactly from the report. Copy it character for character.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    out: list[str] = []
    if set(obj) != set(exp):
        return ["FAIL: keys differ from expected."]
    ef, of = exp["findings"], obj["findings"]
    if len(ef) != len(of):
        out.append(f"FAIL: expected {len(ef)} findings, got {len(of)}.")
    else:
        for i, (e, o) in enumerate(zip(ef, of)):
            for k in ("label", "kind", "status"):
                if not isinstance(o.get(k), str) or o.get(k) != e[k]:
                    out.append(f"FAIL: findings[{i}].{k} expected '{e[k]}', got '{o.get(k)}'.")
    if not _is_int(obj["abnormal_count"]) or int(obj["abnormal_count"]) != int(exp["abnormal_count"]):
        out.append(f"FAIL: abnormal_count expected {exp['abnormal_count']}.")
    if obj["overall"] != exp["overall"]:
        out.append(f"FAIL: overall expected '{exp['overall']}'.")
    return out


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
