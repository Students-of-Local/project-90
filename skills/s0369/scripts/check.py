#!/usr/bin/env python3
"""Two-layer checker for s0369 (security control quality assessment).

Runtime layer: sees only input and output; checks shape, enums, internal consistency.
Grade layer: runtime plus exact comparison with case["expected"].
FIX/FAIL lines name the rule or field that failed, never the expected value.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

RATINGS = ("effective", "needs_improvement", "ineffective")
OVERALLS = ("strong", "adequate", "weak")
TOP_KEYS = {"controls", "effective_count", "needs_improvement_count", "ineffective_count", "overall"}
ROW_KEYS = {"control_id", "rating"}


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
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Reply with JSON only."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    keys = set(obj.keys())
    for k in sorted(TOP_KEYS - keys):
        fixes.append("FIX: Missing key '%s'." % k)
    for k in sorted(keys - TOP_KEYS):
        fixes.append("FIX: Unknown key '%s'; remove it." % k)
    if fixes:
        return fixes

    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    rows = obj["controls"]
    if not isinstance(rows, list) or not rows:
        return ["FIX: 'controls' must be a non-empty list with one entry per scorecard row."]
    tally = {r: 0 for r in RATINGS}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row.keys()) != ROW_KEYS:
            fixes.append("FIX: controls[%d] must have exactly the keys control_id and rating." % i)
            continue
        cid = row["control_id"]
        if not isinstance(cid, str):
            fixes.append("FIX: controls[%d].control_id must be a string." % i)
        elif cid not in text:
            fixes.append("FIX: controls[%d].control_id is not found in the scorecard; copy ids exactly." % i)
        rt = row["rating"]
        if not isinstance(rt, str) or rt not in RATINGS:
            fixes.append("FIX: controls[%d].rating must be one of effective, needs_improvement, ineffective." % i)
        else:
            tally[rt] += 1
    for k in ("effective_count", "needs_improvement_count", "ineffective_count"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: '%s' must be a whole number, 0 or more." % k)
    ov = obj["overall"]
    if not isinstance(ov, str) or ov not in OVERALLS:
        fixes.append("FIX: 'overall' must be one of strong, adequate, weak.")
    if fixes:
        return fixes

    if int(obj["effective_count"]) != tally["effective"]:
        fixes.append("FIX: effective_count does not equal the number of rows you rated effective.")
    if int(obj["needs_improvement_count"]) != tally["needs_improvement"]:
        fixes.append("FIX: needs_improvement_count does not equal the number of rows you rated needs_improvement.")
    if int(obj["ineffective_count"]) != tally["ineffective"]:
        fixes.append("FIX: ineffective_count does not equal the number of rows you rated ineffective.")
    total = len(rows)
    bad = tally["ineffective"]
    eff = tally["effective"]
    if bad * 3 >= total:
        want = "weak"
    elif bad == 0 and eff * 4 >= total * 3:
        want = "strong"
    else:
        want = "adequate"
    if ov != want:
        fixes.append("FIX: 'overall' does not follow the overall rule (step 5) applied to your own counts.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s has the wrong type." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s has wrong or missing keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append("FAIL: %s has the wrong type." % path)
            return
        if len(exp) != len(got):
            errs.append("FAIL: %s has the wrong number of entries." % path)
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s does not match the answer key." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s does not match the answer key." % path)
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s does not match the answer key." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s does not match the answer key." % path)
    else:
        if got != exp:
            errs.append("FAIL: %s does not match the answer key." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output if isinstance(output, str) else "")
    if err or obj is None:
        if not errors:
            errors.append("FAIL: Output is not valid JSON.")
        return errors
    _cmp(case["expected"], obj, "answer", errors)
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
