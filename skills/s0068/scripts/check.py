#!/usr/bin/env python3
"""Two-layer checker for s0068 (loss prevention exception review)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("compliant", "document_variance", "investigate", "missing_approval")
OVERALL = ("all_compliant", "exceptions_found")
TOP_KEYS = ("store", "report_id", "entries", "flagged_count", "overall")


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "output is not text"
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        if len(lines) >= 3 and lines[-1].strip() == "```":
            s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except ValueError as exc:
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj, err = _parse(output)
    if obj is None and err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with one JSON object only, no extra words."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object with keys store, report_id, entries, flagged_count, overall."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append("FIX: Missing key '" + k + "'.")
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append("FIX: Remove unknown key '" + str(k) + "'.")
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    low = text.lower()
    for k in ("store", "report_id"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append("FIX: '" + k + "' must be a non-empty string copied from the report.")
        elif v.lower() not in low:
            fixes.append("FIX: '" + k + "' value '" + v + "' does not appear in the report; copy it exactly.")
    entries = obj["entries"]
    flagged = 0
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: 'entries' must be a non-empty list with one object per exception row.")
    else:
        for i, e in enumerate(entries):
            where = "entries[" + str(i) + "]"
            if not isinstance(e, dict):
                fixes.append("FIX: " + where + " must be an object with ref and decision.")
                continue
            if set(e.keys()) != {"ref", "decision"}:
                fixes.append("FIX: " + where + " must have exactly the keys ref and decision.")
                continue
            ref = e["ref"]
            if not isinstance(ref, str) or not ref:
                fixes.append("FIX: " + where + ".ref must be a string copied from the report.")
            elif ref.lower() not in low:
                fixes.append("FIX: " + where + ".ref '" + ref + "' does not appear in the report; copy it exactly.")
            dec = e["decision"]
            if not isinstance(dec, str) or dec not in DECISIONS:
                fixes.append("FIX: " + where + ".decision must be one of " + ", ".join(DECISIONS) + ".")
            elif dec != "compliant":
                flagged += 1
    fc = obj["flagged_count"]
    if not _is_int(fc):
        fixes.append("FIX: 'flagged_count' must be a whole number, not text or true/false.")
    elif not fixes and int(fc) != flagged:
        fixes.append("FIX: 'flagged_count' is " + str(int(fc)) + " but " + str(flagged) + " entries are not compliant; recount.")
    ov = obj["overall"]
    if not isinstance(ov, str) or ov not in OVERALL:
        fixes.append("FIX: 'overall' must be all_compliant or exceptions_found.")
    elif not fixes:
        want = "all_compliant" if flagged == 0 else "exceptions_found"
        if ov != want:
            fixes.append("FIX: 'overall' must be " + want + " when flagged_count is " + str(flagged) + ".")
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(act, bool) and act == exp):
            errs.append("FAIL: " + path + " expected " + json.dumps(exp))
    elif isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append("FAIL: " + path + " must be an object")
            return
        for k in exp:
            if k not in act:
                errs.append("FAIL: " + path + "." + str(k) + " missing")
            else:
                _cmp(exp[k], act[k], path + "." + str(k), errs)
        for k in act:
            if k not in exp:
                errs.append("FAIL: " + path + "." + str(k) + " unexpected")
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append("FAIL: " + path + " must be a list of length " + str(len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, act)):
            _cmp(a, b, path + "[" + str(i) + "]", errs)
    elif isinstance(exp, str):
        if not (isinstance(act, str) and act == exp):
            errs.append("FAIL: " + path + " expected " + json.dumps(exp))
    elif isinstance(exp, int):
        if not (_is_int(act) and int(act) == exp):
            errs.append("FAIL: " + path + " expected " + str(exp))
    elif isinstance(exp, float):
        ok = isinstance(act, (int, float)) and not isinstance(act, bool) and abs(act - exp) <= 1e-9
        if not ok:
            errs.append("FAIL: " + path + " expected " + str(exp))
    elif exp != act:
        errs.append("FAIL: " + path + " mismatch")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if obj is None:
        if not errors:
            errors.append("FAIL: output is not valid JSON")
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _cmp(expected, obj, "$", errors)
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
