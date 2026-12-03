#!/usr/bin/env python3
"""Two-layer checker for s0274 (survey data preparation)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = ["ok", "duplicate", "missing", "out_of_range"]
GROUPS = ["north", "south", "east"]
TOL = 1e-6


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        while lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _isnum(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _isint(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return ["FIX: Output must be one valid JSON object with no extra text (" + err + ")."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    want = {"records", "groups", "flagged_count", "weighted_mean"}
    if set(obj.keys()) != want:
        return ["FIX: Top-level keys must be exactly records, groups, flagged_count, weighted_mean."]
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)

    recs = obj["records"]
    if not isinstance(recs, list) or not recs:
        return ["FIX: records must be a non-empty list, one entry per data row in file order."]
    rkeys = {"record_id", "status", "sort_position", "adjusted_value", "weight"}
    n_ok = 0
    n_flag = 0
    positions = []
    for k, r in enumerate(recs):
        tag = "records[%d]" % k
        if not isinstance(r, dict) or set(r.keys()) != rkeys:
            fixes.append("FIX: " + tag + " must have exactly keys record_id, status, sort_position, adjusted_value, weight.")
            continue
        if not isinstance(r["record_id"], str) or r["record_id"] not in src:
            fixes.append("FIX: " + tag + " record_id must be copied exactly from the data file.")
        if r["status"] not in STATUSES:
            fixes.append("FIX: " + tag + " status must be one of ok, duplicate, missing, out_of_range.")
        if not _isint(r["sort_position"]) or r["sort_position"] < 1:
            fixes.append("FIX: " + tag + " sort_position must be an integer >= 1.")
        else:
            positions.append(r["sort_position"])
        if not _isnum(r["adjusted_value"]) or not _isnum(r["weight"]):
            fixes.append("FIX: " + tag + " adjusted_value and weight must be plain numbers.")
        elif r["status"] in STATUSES:
            if r["status"] == "ok":
                n_ok += 1
            else:
                n_flag += 1
                if r["adjusted_value"] != 0 or r["weight"] != 0:
                    fixes.append("FIX: " + tag + " is flagged, so adjusted_value and weight must be 0.")
    if sorted(positions) != list(range(1, len(recs) + 1)) and len(positions) == len(recs):
        fixes.append("FIX: sort_position must use each number 1..%d exactly once." % len(recs))

    groups = obj["groups"]
    gkeys = {"group", "valid_count", "weight", "weighted_total"}
    if not isinstance(groups, list) or len(groups) != 3:
        fixes.append("FIX: groups must have exactly 3 entries: north, south, east.")
    else:
        total_valid = 0
        for g, name in zip(groups, GROUPS):
            if not isinstance(g, dict) or set(g.keys()) != gkeys:
                fixes.append("FIX: each groups entry needs keys group, valid_count, weight, weighted_total.")
                continue
            if g["group"] != name:
                fixes.append("FIX: groups must be in order north, south, east (lowercase).")
            if not _isint(g["valid_count"]) or g["valid_count"] < 0:
                fixes.append("FIX: valid_count must be an integer >= 0.")
            else:
                total_valid += g["valid_count"]
            if not _isnum(g["weight"]) or not _isnum(g["weighted_total"]):
                fixes.append("FIX: group weight and weighted_total must be plain numbers.")
        if total_valid != n_ok:
            fixes.append("FIX: valid_count values must add up to the number of ok records (%d)." % n_ok)
    if not _isint(obj["flagged_count"]):
        fixes.append("FIX: flagged_count must be an integer.")
    elif obj["flagged_count"] != n_flag:
        fixes.append("FIX: flagged_count must equal the number of records whose status is not ok (%d)." % n_flag)
    if not _isnum(obj["weighted_mean"]):
        fixes.append("FIX: weighted_mean must be a plain number.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if len(out) >= 8:
        return
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            out.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, (int, float)):
        if not _isnum(got):
            out.append("FAIL: %s must be a number" % path)
        elif isinstance(exp, int) and not _isint(got) and float(got) != float(int(got)):
            out.append("FAIL: %s must be an integer" % path)
        elif abs(float(got) - float(exp)) > TOL:
            out.append("FAIL: %s is wrong (expected %s)" % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append("FAIL: %s must be a list of length %d" % (path, len(exp)))
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _cmp(e, g, "%s[%d]" % (path, i), out)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            out.append("FAIL: %s must have keys %s" % (path, sorted(exp.keys())))
        else:
            for k in exp:
                _cmp(exp[k], got[k], path + "." + k, out)
    else:
        if got != exp:
            out.append("FAIL: %s mismatch" % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return ["FAIL: output is not valid JSON"]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            return ["FAIL: expected answer unreadable"]
    diffs: list[str] = []
    _cmp(expected, obj, "answer", diffs)
    return diffs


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
