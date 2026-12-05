#!/usr/bin/env python3
"""Two-layer checker for s0719 (supervisor notices for major AV repairs).

Layer 1 (runtime): sees only the input text and the answer.
Layer 2 (grade): runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TOP = {"facility", "major_count", "notices"}
ITEM = {"equipment", "supervisor", "estimated_cost", "repair_class", "reason", "notice"}
CLASSES = ("major", "minor", "none")
REASONS = ("vendor_service", "replace_unit", "over_threshold", "not_major")
NOTICES = ("call_now", "email_today", "log_only")


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s)


def _input_text(case_input: Any) -> str:
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    text = _norm(text)
    return re.sub(r"(?<=\d),(?=\d{3})", "", text)


def _load(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty. Reply with one JSON object."
    lines = s.split("\n")
    if len(lines) >= 3 and lines[0].startswith("```") and lines[-1].strip() == "```":
        s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _load(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys facility, major_count, notices."]
    if set(obj.keys()) != TOP:
        fixes.append("FIX: Top-level keys must be exactly facility, major_count, notices.")
        return fixes
    text = _input_text(case_input)
    fac = obj["facility"]
    if not isinstance(fac, str) or not fac.strip():
        fixes.append("FIX: facility must be the facility name as a string.")
    elif _norm(fac) not in text:
        fixes.append("FIX: facility must be copied exactly as written in the log heading.")
    if not _is_int(obj["major_count"]) or obj["major_count"] < 0:
        fixes.append("FIX: major_count must be a whole number (no quotes).")
    notices = obj["notices"]
    if not isinstance(notices, list) or not notices:
        fixes.append("FIX: notices must be a non-empty list with one entry per log row.")
        return fixes
    majors = 0
    for i, n in enumerate(notices, 1):
        tag = "notices[%d]" % i
        if not isinstance(n, dict) or set(n.keys()) != ITEM:
            fixes.append("FIX: %s must have exactly the keys equipment, supervisor, estimated_cost, repair_class, reason, notice." % tag)
            continue
        for k in ("equipment", "supervisor"):
            v = n[k]
            if not isinstance(v, str) or not v.strip():
                fixes.append("FIX: %s.%s must be a string." % (tag, k))
            elif _norm(v) not in text:
                fixes.append("FIX: %s.%s must be copied exactly as written in the log." % (tag, k))
        c = n["estimated_cost"]
        if not _is_int(c) or c < 0:
            fixes.append("FIX: %s.estimated_cost must be a whole number without $, commas or quotes." % tag)
        elif not re.search(r"(?<!\d)%d(?!\d)" % int(c), text):
            fixes.append("FIX: %s.estimated_cost %s does not appear in the log; remove commas but keep every digit." % (tag, c))
        for k, allowed in (("repair_class", CLASSES), ("reason", REASONS), ("notice", NOTICES)):
            if not isinstance(n[k], str) or n[k] not in allowed:
                fixes.append("FIX: %s.%s must be one of %s." % (tag, k, ", ".join(allowed)))
        if all(isinstance(n[k], str) for k in ("repair_class", "reason", "notice")):
            is_major = n["repair_class"] == "major"
            if is_major:
                majors += 1
            if is_major != (n["reason"] != "not_major"):
                fixes.append("FIX: %s: reason is not_major exactly when repair_class is minor or none." % tag)
            if is_major != (n["notice"] != "log_only"):
                fixes.append("FIX: %s: notice is log_only exactly when repair_class is minor or none." % tag)
    if _is_int(obj["major_count"]) and not fixes and obj["major_count"] != majors:
        fixes.append("FIX: major_count must equal the number of notices with repair_class major (%d)." % majors)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has wrong keys" % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s must be a list of %d entries" % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-6:
            errs.append("FAIL: %s expected %r" % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s expected %r" % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _load(output)
    if err or obj is None:
        return errors or [err or "FAIL: unreadable output"]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    if isinstance(expected, dict) and set(expected.keys()) == {"answer"}:
        expected = expected["answer"]
    if expected is None:
        return errors + ["FAIL: case has no expected answer"]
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
