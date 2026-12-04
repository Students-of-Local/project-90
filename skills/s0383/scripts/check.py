#!/usr/bin/env python3
"""Two-layer checker for s0383 (feeder loading study report)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TOP = ["project_name", "study_type", "feeders", "watch_count", "overloaded_count",
       "max_loading_percent", "recommendation"]
ROW = ["feeder_id", "rated_a", "peak_reading_a", "projected_peak_a", "loading_percent", "status"]
STUDY = {"existing", "potential"}
STATUS = {"normal", "watch", "overloaded"}
REC = {"no_action", "monitor", "upgrade_required"}
TOL = 0.001


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _status_for(tenths: int) -> str:
    if tenths < 800:
        return "normal"
    if tenths <= 1000:
        return "watch"
    return "overloaded"


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output.strip())
    except ValueError:
        return ["FIX: Output must be one raw JSON object only: no ``` fences, no extra text before or after."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    missing = [k for k in TOP if k not in data]
    extra = [k for k in data if k not in TOP]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra))
    if missing:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    tokens = set(re.findall(r"\d+", text.replace(",", "")))

    pn = data["project_name"]
    if not isinstance(pn, str):
        fixes.append("FIX: project_name must be a string.")
    elif pn not in text:
        fixes.append("FIX: project_name must be copied exactly from the input.")
    if data["study_type"] not in STUDY or not isinstance(data["study_type"], str):
        fixes.append('FIX: study_type must be "existing" or "potential".')
    if data["recommendation"] not in REC or not isinstance(data["recommendation"], str):
        fixes.append('FIX: recommendation must be "no_action", "monitor" or "upgrade_required".')
    for k in ("watch_count", "overloaded_count"):
        if not _is_int(data[k]) or data[k] < 0:
            fixes.append(f"FIX: {k} must be a whole number, 0 or more.")
    if not _is_num(data["max_loading_percent"]):
        fixes.append("FIX: max_loading_percent must be a plain number.")
    feeders = data["feeders"]
    if not isinstance(feeders, list) or not feeders:
        fixes.append("FIX: feeders must be a non-empty list.")
        return fixes

    statuses: list[str] = []
    pcts: list[float] = []
    for i, r in enumerate(feeders, 1):
        tag = f"feeders[{i}]"
        if not isinstance(r, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        miss = [k for k in ROW if k not in r]
        ext = [k for k in r if k not in ROW]
        if miss:
            fixes.append(f"FIX: {tag} missing keys: " + ", ".join(miss))
        if ext:
            fixes.append(f"FIX: {tag} remove unknown keys: " + ", ".join(ext))
        if miss:
            continue
        fid = r["feeder_id"]
        if not isinstance(fid, str) or fid not in text:
            fixes.append(f"FIX: {tag} feeder_id must be copied exactly from the input.")
        ints_ok = True
        for k in ("rated_a", "peak_reading_a", "projected_peak_a"):
            if not _is_int(r[k]) or r[k] < 0:
                fixes.append(f"FIX: {tag} {k} must be a whole number.")
                ints_ok = False
        if not _is_num(r["loading_percent"]):
            fixes.append(f"FIX: {tag} loading_percent must be a plain number (no % sign).")
            ints_ok = False
        if r["status"] not in STATUS or not isinstance(r["status"], str):
            fixes.append(f'FIX: {tag} status must be "normal", "watch" or "overloaded".')
        if not ints_ok:
            continue
        rated, peak, proj = int(r["rated_a"]), int(r["peak_reading_a"]), int(r["projected_peak_a"])
        if str(rated) not in tokens:
            fixes.append(f"FIX: {tag} rated_a {rated} is not a number in the input.")
        if str(peak) not in tokens:
            fixes.append(f"FIX: {tag} peak_reading_a {peak} is not one of the readings in the input.")
        if proj < peak:
            fixes.append(f"FIX: {tag} projected_peak_a cannot be below peak_reading_a.")
        if data["study_type"] == "existing" and proj != peak:
            fixes.append(f"FIX: {tag} existing study: projected_peak_a must equal peak_reading_a.")
        if rated <= 0:
            fixes.append(f"FIX: {tag} rated_a must be above 0.")
            continue
        t = (proj * 2000 + rated) // (2 * rated)
        if abs(r["loading_percent"] - t / 10) > TOL:
            fixes.append(f"FIX: {tag} loading_percent should be {t / 10} (projected_peak_a*100/rated_a, 1 decimal).")
        st = _status_for(round(r["loading_percent"] * 10))
        if r["status"] != st:
            fixes.append(f'FIX: {tag} status should be "{st}" for loading_percent {r["loading_percent"]}.')
        statuses.append(r["status"])
        pcts.append(float(r["loading_percent"]))

    if len(statuses) == len(feeders):
        w = statuses.count("watch")
        o = statuses.count("overloaded")
        if _is_int(data["watch_count"]) and int(data["watch_count"]) != w:
            fixes.append(f"FIX: watch_count should be {w}.")
        if _is_int(data["overloaded_count"]) and int(data["overloaded_count"]) != o:
            fixes.append(f"FIX: overloaded_count should be {o}.")
        if _is_num(data["max_loading_percent"]) and abs(data["max_loading_percent"] - max(pcts)) > TOL:
            fixes.append(f"FIX: max_loading_percent should be {max(pcts)}.")
        rec = "upgrade_required" if o else ("monitor" if w else "no_action")
        if data["recommendation"] != rec:
            fixes.append(f'FIX: recommendation should be "{rec}".')
    return fixes


def _diff(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        for k in exp:
            if k not in got:
                errs.append(f"FAIL: {path}.{k} missing.")
            else:
                _diff(exp[k], got[k], f"{path}.{k}", errs)
        for k in got:
            if k not in exp:
                errs.append(f"FAIL: {path}.{k} unexpected key.")
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append(f"FAIL: {path} should be a list.")
            return
        if len(exp) != len(got):
            errs.append(f"FAIL: {path} has {len(got)} items, expected {len(exp)}.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _diff(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} wrong text.")
    elif _is_num(exp):
        if not _is_num(got):
            errs.append(f"FAIL: {path} should be a number.")
        elif isinstance(exp, int) and not _is_int(got):
            errs.append(f"FAIL: {path} should be a whole number.")
        elif abs(float(got) - float(exp)) > TOL:
            errs.append(f"FAIL: {path} wrong value.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    try:
        got = json.loads(output.strip())
    except (ValueError, AttributeError):
        return errors or ["FAIL: output is not JSON."]
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    _diff(exp, got, "$", errors)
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
