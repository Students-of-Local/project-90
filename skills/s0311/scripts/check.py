#!/usr/bin/env python3
"""Two-layer checker for s0311 (metadata, entity relationships, process flow).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus comparison with case["expected"].
Arrays of objects are compared as multisets, so row order does not matter.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ("process_name", "metadata", "relationships", "process_flow")

SPEC = {
    "metadata": {
        "table_name": "copy",
        "column_name": "copy",
        "column_class": ("key", "measure", "time", "attribute"),
        "required": ("yes", "no"),
    },
    "relationships": {
        "parent_table": "copy",
        "child_table": "copy",
        "cardinality": ("one_to_one", "one_to_many"),
        "parent_participation": ("mandatory", "optional"),
    },
    "process_flow": {
        "step_name": "copy",
        "flow_position": "int",
        "lane_change": ("start", "handoff", "same_lane"),
    },
}


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:  # noqa: BLE001
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object only."]
    data, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with one JSON object only, no extra words."]
    if not isinstance(data, dict):
        return ["FIX: The JSON must be an object with keys process_name, metadata, relationships, process_flow."]
    fixes: list[str] = []
    text = _text(case_input)
    keys = set(data.keys())
    for k in TOP_KEYS:
        if k not in keys:
            fixes.append("FIX: Missing top-level key " + k + ".")
    for k in sorted(keys - set(TOP_KEYS)):
        fixes.append("FIX: Remove unknown top-level key " + k + ".")
    if fixes:
        return fixes
    pn = data["process_name"]
    if not isinstance(pn, str):
        fixes.append("FIX: process_name must be a string.")
    elif pn not in text:
        fixes.append("FIX: process_name '" + pn + "' is not written exactly like that in the input. Copy it character for character.")
    for arr, spec in SPEC.items():
        rows = data[arr]
        if not isinstance(rows, list) or not rows:
            fixes.append("FIX: " + arr + " must be a non-empty array.")
            continue
        for i, row in enumerate(rows):
            where = arr + "[" + str(i) + "]"
            if not isinstance(row, dict):
                fixes.append("FIX: " + where + " must be an object.")
                continue
            for f in spec:
                if f not in row:
                    fixes.append("FIX: " + where + " is missing " + f + ".")
            for f in sorted(set(row) - set(spec)):
                fixes.append("FIX: " + where + " has unknown key " + f + ". Remove it.")
            for f, kind in spec.items():
                if f not in row:
                    continue
                v = row[f]
                if kind == "copy":
                    if not isinstance(v, str):
                        fixes.append("FIX: " + where + "." + f + " must be a string.")
                    elif v not in text:
                        fixes.append("FIX: " + where + "." + f + " '" + v + "' is not written like that in the input. Copy the name exactly.")
                elif kind == "int":
                    if not _is_int(v):
                        fixes.append("FIX: " + where + "." + f + " must be a whole number, not text.")
                    elif v < 1:
                        fixes.append("FIX: " + where + "." + f + " must be 1 or more.")
                else:
                    if not isinstance(v, str) or v not in kind:
                        fixes.append("FIX: " + where + "." + f + " must be one of " + ", ".join(kind) + ".")
    flow = data["process_flow"]
    if isinstance(flow, list) and flow and all(isinstance(r, dict) and _is_int(r.get("flow_position")) for r in flow):
        pos = sorted(int(r["flow_position"]) for r in flow)
        if pos != list(range(1, len(flow) + 1)):
            fixes.append("FIX: flow_position values must be 1.." + str(len(flow)) + " each used once (rank by sequence_no, smallest = 1).")
        for i, r in enumerate(flow):
            is_start = r.get("lane_change") == "start"
            if (int(r["flow_position"]) == 1) != is_start:
                fixes.append("FIX: process_flow[" + str(i) + "]: lane_change is 'start' only for flow_position 1.")
    return fixes


def _norm(x: Any) -> Any:
    if isinstance(x, bool):
        return x
    if isinstance(x, float) and x == x and x not in (float("inf"), float("-inf")) and x.is_integer():
        return int(x)
    if isinstance(x, dict):
        return {k: _norm(x[k]) for k in sorted(x)}
    if isinstance(x, list):
        items = [_norm(i) for i in x]
        return sorted(items, key=lambda i: json.dumps(i, sort_keys=True, ensure_ascii=False))
    return x


def _dump(x: Any) -> str:
    return json.dumps(_norm(x), sort_keys=True, ensure_ascii=False)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    data, err = _parse(output if isinstance(output, str) else "")
    if err is not None or not isinstance(data, dict):
        errors.append("FAIL: output is not a JSON object.")
        return errors
    if not isinstance(expected, dict):
        errors.append("FAIL: case has no expected object.")
        return errors
    for k in sorted(set(expected) | set(data)):
        if k not in data:
            errors.append("FAIL: missing field " + k + ".")
        elif k not in expected:
            errors.append("FAIL: unexpected field " + k + ".")
        elif _dump(data[k]) != _dump(expected[k]):
            errors.append("FAIL: field " + k + " differs from the expected answer.")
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
