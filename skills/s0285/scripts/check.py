#!/usr/bin/env python3
"""Two-layer checker for s0285 (documentation index).

Layer 1 (check_runtime): sees only the input text and the student's answer.
Layer 2 (check_grade): runtime checks plus exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SECTIONS = ["design_specification", "installation_instructions", "system_information"]
MISSING = ["none"] + SECTIONS
COUNT_KEY = {
    "design_specification": "design_specification_count",
    "installation_instructions": "installation_instructions_count",
    "system_information": "system_information_count",
}
TOP = [
    "system_name",
    "release",
    "entries",
    "design_specification_count",
    "installation_instructions_count",
    "system_information_count",
    "missing_section",
]
ENTRY = ["entry_id", "component", "section", "install_order"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: Any) -> tuple[Any, list[str]]:
    text = output.strip() if isinstance(output, str) else ""
    if not text:
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _shape(obj: dict) -> list[str]:
    fx: list[str] = []
    missing = [k for k in TOP if k not in obj]
    extra = [k for k in obj if k not in TOP]
    if missing:
        fx.append("FIX: Missing key(s): " + ", ".join(missing) + ".")
    if extra:
        fx.append("FIX: Remove unknown key(s): " + ", ".join(str(k) for k in extra) + ".")
    if fx:
        return fx
    for k in ("system_name", "release"):
        if not isinstance(obj[k], str):
            fx.append("FIX: " + k + " must be a string.")
    ents = obj["entries"]
    if not isinstance(ents, list) or not ents:
        fx.append("FIX: entries must be a non-empty list with one object per note line.")
        return fx
    for n, e in enumerate(ents, 1):
        if not isinstance(e, dict):
            fx.append("FIX: entries item %d must be an object." % n)
            continue
        if sorted(e.keys()) != sorted(ENTRY):
            fx.append("FIX: entries item %d must have exactly the keys %s." % (n, ", ".join(ENTRY)))
            continue
        for k in ("entry_id", "component"):
            if not isinstance(e[k], str):
                fx.append("FIX: entries item %d: %s must be a string." % (n, k))
        if not isinstance(e["section"], str) or e["section"] not in SECTIONS:
            fx.append("FIX: entries item %d: section must be one of %s." % (n, ", ".join(SECTIONS)))
        if not _is_int(e["install_order"]) or e["install_order"] < 0:
            fx.append("FIX: entries item %d: install_order must be a whole number, 0 or more." % n)
    for k in COUNT_KEY.values():
        if not _is_int(obj[k]) or obj[k] < 0:
            fx.append("FIX: " + k + " must be a whole number, 0 or more.")
    if not isinstance(obj["missing_section"], str) or obj["missing_section"] not in MISSING:
        fx.append("FIX: missing_section must be one of " + ", ".join(MISSING) + ".")
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    fixes = _shape(obj)
    if fixes:
        return fixes
    ents = obj["entries"]
    # consistency: counts
    tally = {s: 0 for s in SECTIONS}
    for e in ents:
        tally[e["section"]] += 1
    for s in SECTIONS:
        if int(obj[COUNT_KEY[s]]) != tally[s]:
            fixes.append("FIX: %s is %s but %d entries have section %s. Recount." % (COUNT_KEY[s], obj[COUNT_KEY[s]], tally[s], s))
    # consistency: install order
    inst = [int(e["install_order"]) for e in ents if e["section"] == "installation_instructions"]
    if sorted(inst) != list(range(1, len(inst) + 1)):
        fixes.append("FIX: install_order of installation_instructions entries must be 1..%d, each used once." % len(inst))
    if any(int(e["install_order"]) != 0 for e in ents if e["section"] != "installation_instructions"):
        fixes.append("FIX: install_order must be 0 for entries that are not installation_instructions.")
    # consistency: missing section
    want = "none"
    for s in SECTIONS:
        if tally[s] == 0:
            want = s
            break
    if obj["missing_section"] != want:
        fixes.append("FIX: missing_section should be %s given the counts." % want)
    # input cross-checks
    inp = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if obj["system_name"] not in inp:
        fixes.append("FIX: system_name must be copied exactly from the header.")
    if obj["release"] not in inp:
        fixes.append("FIX: release must be copied exactly from the header.")
    ids = [e["entry_id"] for e in ents]
    if len(set(ids)) != len(ids):
        fixes.append("FIX: each note line must appear once in entries.")
    for e in ents:
        if e["entry_id"] not in inp:
            fixes.append("FIX: entry_id %s is not in the notes; copy ids exactly." % e["entry_id"])
        if e["component"] not in inp:
            fixes.append("FIX: component %s is not in the notes; copy names exactly." % e["component"])
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        for k in exp:
            if k not in got:
                errs.append("FAIL: %s.%s is missing." % (path, k))
            else:
                _cmp(exp[k], got[k], path + "." + k, errs)
        for k in got:
            if k not in exp:
                errs.append("FAIL: %s.%s is not expected." % (path, k))
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append("FAIL: %s should be a list." % path)
            return
        if len(got) != len(exp):
            errs.append("FAIL: %s has %d items, expected %d." % (path, len(got), len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s is %r, expected %r." % (path, got, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s is %r, expected %r." % (path, got, exp))
    else:
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s is %r, expected %r." % (path, got, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FAIL: case expected value is not valid JSON."]
    errs: list[str] = []
    _cmp(expected, obj, "answer", errs)
    return errs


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
