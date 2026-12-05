#!/usr/bin/env python3
"""Two-layer checker for s0512 (locate and obtain geographic databases)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("select", "reject_theme", "reject_area", "reject_year",
             "reject_resolution", "reject_format", "reject_fee")
STEPS = ("download", "submit_request", "purchase", "sign_agreement", "none")
TOP_KEYS = {"datasets", "selected_count", "total_fee", "best_pick"}
ROW_KEYS = {"dataset_id", "provider", "decision", "obtain_step"}
TOL = 0.001


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with only one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        return ["FIX: Top-level keys must be exactly datasets, selected_count, total_fee, best_pick. Missing: %s. Extra: %s." % (missing, extra)]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    rows = obj["datasets"]
    if not isinstance(rows, list) or not rows:
        return ["FIX: datasets must be a non-empty list with one object per catalog entry."]
    sel = 0
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict) or set(r.keys()) != ROW_KEYS:
            fixes.append("FIX: datasets item %d must have exactly dataset_id, provider, decision, obtain_step." % i)
            continue
        for k in ("dataset_id", "provider"):
            v = r[k]
            if not isinstance(v, str):
                fixes.append("FIX: datasets item %d %s must be a string." % (i, k))
            elif v not in text:
                fixes.append("FIX: datasets item %d %s '%s' is not written like that in the input; copy it character for character." % (i, k, v))
        dec, step = r["decision"], r["obtain_step"]
        if dec not in DECISIONS or not isinstance(dec, str):
            fixes.append("FIX: datasets item %d decision must be one of %s." % (i, ", ".join(DECISIONS)))
            continue
        if step not in STEPS or not isinstance(step, str):
            fixes.append("FIX: datasets item %d obtain_step must be one of %s." % (i, ", ".join(STEPS)))
            continue
        if dec == "select":
            sel += 1
            if step == "none":
                fixes.append("FIX: datasets item %d is selected, so obtain_step cannot be none." % i)
        elif step != "none":
            fixes.append("FIX: datasets item %d is rejected, so obtain_step must be none." % i)
    sc = obj["selected_count"]
    if not _is_int(sc):
        fixes.append("FIX: selected_count must be an integer.")
    elif int(sc) != sel:
        fixes.append("FIX: selected_count is %s but %d entries have decision select." % (sc, sel))
    tf = obj["total_fee"]
    if not _is_num(tf) or tf < 0:
        fixes.append("FIX: total_fee must be a non-negative number without $ or commas.")
    bp = obj["best_pick"]
    if not _is_int(bp):
        fixes.append("FIX: best_pick must be an integer.")
    else:
        bp = int(bp)
        if sel == 0 and bp != 0:
            fixes.append("FIX: nothing is selected, so best_pick must be 0.")
        elif sel > 0:
            if bp < 1 or bp > len(rows):
                fixes.append("FIX: best_pick must be a catalog position from 1 to %d." % len(rows))
            else:
                r = rows[bp - 1]
                if isinstance(r, dict) and r.get("decision") != "select":
                    fixes.append("FIX: best_pick must point to a selected entry.")
    return fixes


def _cmp(exp: Any, out: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(out, bool) or out != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, (int, float)):
        if not _is_num(out):
            errs.append("FAIL: %s must be a number." % path)
        elif isinstance(exp, int) and not _is_int(out):
            errs.append("FAIL: %s must be a whole number." % path)
        elif abs(float(out) - float(exp)) > TOL:
            errs.append("FAIL: %s is wrong (expected %r, got %r)." % (path, exp, out))
    elif isinstance(exp, str):
        if not isinstance(out, str) or out != exp:
            errs.append("FAIL: %s should be %r, got %r." % (path, exp, out))
    elif isinstance(exp, list):
        if not isinstance(out, list):
            errs.append("FAIL: %s must be a list." % path)
        elif len(out) != len(exp):
            errs.append("FAIL: %s has %d items, expected %d." % (path, len(out), len(exp)))
        else:
            for i, (e, o) in enumerate(zip(exp, out)):
                _cmp(e, o, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(out, dict):
            errs.append("FAIL: %s must be an object." % path)
        else:
            if set(out.keys()) != set(exp.keys()):
                errs.append("FAIL: %s has wrong keys." % path)
            for k, e in exp.items():
                if k not in out:
                    errs.append("FAIL: %s.%s missing." % (path, k))
                else:
                    _cmp(e, out[k], "%s.%s" % (path, k), errs)
    elif exp != out:
        errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    errs: list[str] = []
    _cmp(expected, obj, "answer", errs)
    return errors + errs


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
