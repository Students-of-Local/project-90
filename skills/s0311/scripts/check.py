#!/usr/bin/env python3
"""Two-layer checker for s0311 (warehouse documentation JSON)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP = ["system_name", "process_name", "entities", "relationships", "process_flow"]
CLASSES = {"text", "integer", "date_time", "decimal"}
ROLES = {"key", "measure", "descriptor"}
CARD = {"one_to_one", "one_to_many"}
LINK = {"mandatory", "optional"}
KINDS = {"start", "middle", "end"}


def _parse(output: Any) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def _keys(obj: Any, keys: list, label: str, fx: list) -> bool:
    if not isinstance(obj, dict):
        fx.append("FIX: %s must be an object." % label)
        return False
    if set(obj) != set(keys):
        fx.append("FIX: %s must have exactly the keys %s." % (label, ", ".join(keys)))
        return False
    return True


def _in(v: Any, allowed: set) -> bool:
    return isinstance(v, str) and v in allowed


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    return isinstance(v, int) or (isinstance(v, float) and v.is_integer())


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be one raw JSON object, no ``` fences, no extra text."]
    fx: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not _keys(data, TOP, "Output", fx):
        return fx

    def seen(v: Any, label: str) -> None:
        if not isinstance(v, str) or v not in text:
            fx.append("FIX: %s %r is not copied exactly from the input." % (label, v))

    seen(data["system_name"], "system_name")
    seen(data["process_name"], "process_name")
    for k in ("entities", "relationships", "process_flow"):
        if not isinstance(data[k], list) or not data[k]:
            fx.append("FIX: %s must be a non-empty list." % k)
    if fx:
        return fx
    for e in data["entities"]:
        if not _keys(e, ["name", "columns"], "entity", fx):
            continue
        seen(e["name"], "table name")
        if not isinstance(e["columns"], list) or not e["columns"]:
            fx.append("FIX: columns must be a non-empty list.")
            continue
        for c in e["columns"]:
            if not _keys(c, ["name", "data_class", "warehouse_role"], "column", fx):
                continue
            seen(c["name"], "column name")
            if not _in(c["data_class"], CLASSES):
                fx.append("FIX: data_class must be text, integer, date_time or decimal.")
            if not _in(c["warehouse_role"], ROLES):
                fx.append("FIX: warehouse_role must be key, measure or descriptor.")
    for r in data["relationships"]:
        if not _keys(r, ["child_entity", "parent_entity", "cardinality", "parent_link"], "relationship", fx):
            continue
        seen(r["child_entity"], "child_entity")
        seen(r["parent_entity"], "parent_entity")
        if not _in(r["cardinality"], CARD):
            fx.append("FIX: cardinality must be one_to_one or one_to_many.")
        if not _in(r["parent_link"], LINK):
            fx.append("FIX: parent_link must be mandatory or optional.")
    flow = data["process_flow"]
    n = len(flow)
    pos = []
    for s in flow:
        if not _keys(s, ["step", "position", "step_kind"], "process step", fx):
            continue
        seen(s["step"], "step")
        p = s["position"]
        if not _isint(p) or p < 1 or p > n:
            fx.append("FIX: position must be an integer from 1 to %d." % n)
            continue
        pos.append(int(p))
        if not _in(s["step_kind"], KINDS):
            fx.append("FIX: step_kind must be start, middle or end.")
        else:
            want = "start" if p == 1 else ("end" if p == n else "middle")
            if s["step_kind"] != want:
                fx.append("FIX: step %r at position %d must have step_kind %s." % (s["step"], p, want))
    if len(pos) == n and sorted(pos) != list(range(1, n + 1)):
        fx.append("FIX: positions must use each number 1..%d exactly once." % n)
    return fx


def _cmp(exp: Any, got: Any, path: str, errs: list) -> None:
    if len(errs) >= 8:
        return
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append("FAIL: %s differs." % path)
    elif isinstance(exp, int):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or (isinstance(got, float) and not got.is_integer()) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s must be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif exp != got:
        errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        parsed = _parse(expected)
        if parsed is not None:
            expected = parsed
    got = _parse(output) if isinstance(output, str) else None
    if got is None:
        if not errors:
            errors.append("FAIL: output is not valid JSON.")
        return errors
    _cmp(expected, got, "output", errors)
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
