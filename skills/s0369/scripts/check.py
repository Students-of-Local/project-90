#!/usr/bin/env python3
"""Two-layer checker for s0369 (security control scorecard)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

RATINGS = ("effective", "needs_improvement", "ineffective")
OVERALL = ("strong", "adequate", "weak")
TOP_KEYS = {"controls", "effective_count", "needs_improvement_count", "ineffective_count", "overall_quality"}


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
        return None, "FIX: Output is not valid JSON (%s). Reply with one raw JSON object only." % str(exc)[:60]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _overall(ne: int, ni: int) -> str:
    if ni >= 1:
        return "weak"
    if ne >= 1:
        return "adequate"
    return "strong"


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    keys = set(obj.keys())
    for k in sorted(TOP_KEYS - keys):
        fixes.append("FIX: Missing key '%s'." % k)
    for k in sorted(keys - TOP_KEYS):
        fixes.append("FIX: Remove extra key '%s'." % k)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    controls = obj["controls"]
    tally = {r: 0 for r in RATINGS}
    if not isinstance(controls, list) or not controls:
        fixes.append("FIX: 'controls' must be a non-empty list with one entry per control row.")
    else:
        for i, c in enumerate(controls):
            if not isinstance(c, dict) or set(c.keys()) != {"control_id", "rating"}:
                fixes.append("FIX: controls[%d] must have exactly control_id and rating." % i)
                continue
            cid, rt = c["control_id"], c["rating"]
            if not isinstance(cid, str):
                fixes.append("FIX: controls[%d].control_id must be a string." % i)
            elif cid not in text:
                fixes.append("FIX: control_id '%s' is not in the input; copy the ID exactly." % cid)
            if rt not in RATINGS or not isinstance(rt, str):
                fixes.append("FIX: controls[%d].rating must be one of effective, needs_improvement, ineffective." % i)
            else:
                tally[rt] += 1
    counts = {}
    for key, r in (("effective_count", "effective"), ("needs_improvement_count", "needs_improvement"), ("ineffective_count", "ineffective")):
        v = obj[key]
        if not _is_int(v) or v < 0:
            fixes.append("FIX: %s must be a whole number." % key)
        else:
            counts[key] = int(v)
            if isinstance(controls, list) and counts[key] != tally[r]:
                fixes.append("FIX: %s is %d but the ratings list has %d." % (key, counts[key], tally[r]))
    ov = obj["overall_quality"]
    if not isinstance(ov, str) or ov not in OVERALL:
        fixes.append("FIX: overall_quality must be strong, adequate or weak.")
    elif isinstance(controls, list):
        want = _overall(tally["needs_improvement"], tally["ineffective"])
        if ov != want:
            fixes.append("FIX: overall_quality should be '%s' (weak if any ineffective, else adequate if any needs_improvement, else strong)." % want)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    if not isinstance(obj, dict) or not isinstance(exp, dict):
        return ["FAIL: output or expected is not an object."]
    out: list[str] = []
    if set(obj.keys()) != set(exp.keys()):
        out.append("FAIL: keys differ from expected.")
    ec, oc = exp["controls"], obj.get("controls")
    if not isinstance(oc, list) or len(oc) != len(ec):
        out.append("FAIL: controls length differs from expected.")
    else:
        for i, (e, o) in enumerate(zip(ec, oc)):
            if not isinstance(o, dict) or set(o.keys()) != set(e.keys()):
                out.append("FAIL: controls[%d] keys differ." % i)
                continue
            if not isinstance(o["control_id"], str) or o["control_id"] != e["control_id"]:
                out.append("FAIL: controls[%d].control_id expected %r." % (i, e["control_id"]))
            if not isinstance(o["rating"], str) or o["rating"] != e["rating"]:
                out.append("FAIL: controls[%d].rating expected %r." % (i, e["rating"]))
    for key in ("effective_count", "needs_improvement_count", "ineffective_count"):
        v = obj.get(key)
        if not _is_int(v) or int(v) != int(exp[key]):
            out.append("FAIL: %s expected %s." % (key, exp[key]))
    v = obj.get("overall_quality")
    if not isinstance(v, str) or v != exp["overall_quality"]:
        out.append("FAIL: overall_quality expected %r." % exp["overall_quality"])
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
