#!/usr/bin/env python3
"""Two-layer checker for s0317 (QA test specification handoff)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP = ["game_title", "build_number", "features", "total_test_cases", "p1_feature_count"]
FEAT = ["feature_id", "feature_name", "test_type", "qa_team", "priority", "test_case_count"]
TEAM_OF = {
    "gameplay_functional": "gameplay_qa",
    "ui_usability": "gameplay_qa",
    "audio_sync": "media_qa",
    "network_load": "online_qa",
    "balance_exploit": "systems_qa",
    "save_integrity": "systems_qa",
    "none": "none",
}
PRIORITIES = ["P1", "P2", "P3", "none"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse(output: Any) -> tuple[Any, list[str]]:
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 3 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Reply with only one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    for k in TOP:
        if k not in obj:
            fixes.append("FIX: Missing key '%s'." % k)
    for k in obj:
        if k not in TOP:
            fixes.append("FIX: Remove unknown key '%s'." % k)
    if fixes:
        return fixes
    for k in ("game_title", "build_number"):
        v = obj[k]
        if not isinstance(v, str):
            fixes.append("FIX: '%s' must be a string." % k)
        elif v not in text:
            fixes.append("FIX: '%s' value '%s' is not written like that in the input; copy it exactly." % (k, v))
    for k in ("total_test_cases", "p1_feature_count"):
        if not _is_int(obj[k]):
            fixes.append("FIX: '%s' must be a whole number, not text." % k)
    feats = obj["features"]
    if not isinstance(feats, list) or not feats:
        fixes.append("FIX: 'features' must be a non-empty list with one entry per feature.")
        return fixes
    total = 0
    p1 = 0
    ok = True
    for i, f in enumerate(feats):
        tag = "features[%d]" % i
        if not isinstance(f, dict):
            fixes.append("FIX: %s must be an object." % tag)
            ok = False
            continue
        bad = False
        for k in FEAT:
            if k not in f:
                fixes.append("FIX: %s is missing '%s'." % (tag, k))
                bad = True
        for k in f:
            if k not in FEAT:
                fixes.append("FIX: %s has unknown key '%s'." % (tag, k))
                bad = True
        if bad:
            ok = False
            continue
        for k in ("feature_id", "feature_name"):
            if not isinstance(f[k], str):
                fixes.append("FIX: %s '%s' must be a string." % (tag, k))
                ok = False
            elif f[k] not in text:
                fixes.append("FIX: %s '%s' value '%s' is not in the input; copy it exactly." % (tag, k, f[k]))
                ok = False
        if f["test_type"] not in TEAM_OF or not isinstance(f["test_type"], str):
            fixes.append("FIX: %s test_type must be one of %s." % (tag, ", ".join(TEAM_OF)))
            ok = False
            continue
        if not isinstance(f["qa_team"], str) or f["qa_team"] not in TEAM_OF.values():
            fixes.append("FIX: %s qa_team must be gameplay_qa, media_qa, online_qa, systems_qa or none." % tag)
            ok = False
            continue
        if not isinstance(f["priority"], str) or f["priority"] not in PRIORITIES:
            fixes.append("FIX: %s priority must be P1, P2, P3 or none." % tag)
            ok = False
            continue
        if not _is_int(f["test_case_count"]) or f["test_case_count"] < 0:
            fixes.append("FIX: %s test_case_count must be a whole number of 0 or more." % tag)
            ok = False
            continue
        if TEAM_OF[f["test_type"]] != f["qa_team"]:
            fixes.append("FIX: %s qa_team does not match test_type; use the area table." % tag)
        deferred = f["priority"] == "none"
        if deferred != (f["test_type"] == "none") or deferred != (f["qa_team"] == "none"):
            fixes.append("FIX: %s deferred features need test_type, qa_team and priority all 'none'; others need none of them 'none'." % tag)
        if deferred and int(f["test_case_count"]) != 0:
            fixes.append("FIX: %s deferred feature must have test_case_count 0." % tag)
        if not deferred and int(f["test_case_count"]) < 1:
            fixes.append("FIX: %s an in-build feature needs at least 1 test case (criteria times platforms)." % tag)
        total += int(f["test_case_count"])
        if f["priority"] == "P1":
            p1 += 1
    if ok and _is_int(obj["total_test_cases"]) and int(obj["total_test_cases"]) != total:
        fixes.append("FIX: total_test_cases must equal the sum of test_case_count (%d)." % total)
    if ok and _is_int(obj["p1_feature_count"]) and int(obj["p1_feature_count"]) != p1:
        fixes.append("FIX: p1_feature_count must equal the number of P1 features (%d)." % p1)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s expected a list of %d items." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif got != exp:
        errs.append("FAIL: %s expected %r." % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _cmp(expected, obj, "answer", errors)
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
