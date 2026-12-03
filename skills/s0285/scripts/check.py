#!/usr/bin/env python3
"""Two-layer checker for s0285 (documentation plan from handover notes)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOC_OF = {
    "requirement": "design_specification",
    "interface": "design_specification",
    "data_model": "design_specification",
    "prerequisite": "installation_instructions",
    "install_step": "installation_instructions",
    "configuration": "installation_instructions",
    "verification": "installation_instructions",
    "contact": "system_information",
    "license": "system_information",
    "known_issue": "system_information",
    "backup_schedule": "system_information",
}
DECISION = {"confirmed": "publish", "draft": "hold_for_review"}
TOP_KEYS = ["system_name", "doc_version", "entries", "design_count", "install_count", "info_count", "held_count"]
ENTRY_KEYS = ["text", "category", "status", "document", "seq", "decision"]


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = chr(10).join(lines).strip()
    try:
        return json.loads(s), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Answer with one JSON object."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Give exactly one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + "."]
    for k in ("system_name", "doc_version"):
        if not isinstance(obj[k], str):
            fixes.append("FIX: " + k + " must be a string.")
    for k in ("design_count", "install_count", "info_count", "held_count"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: " + k + " must be a non-negative JSON integer.")
    entries = obj["entries"]
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: entries must be a non-empty list, one item per note in input order.")
        return fixes
    text_in = case_input if isinstance(case_input, str) else None
    if text_in is not None:
        for k in ("system_name", "doc_version"):
            if isinstance(obj[k], str) and obj[k] not in text_in:
                fixes.append("FIX: " + k + " must be copied exactly from the heading of the notes.")
    seen = {"design_specification": 0, "installation_instructions": 0, "system_information": 0}
    held = 0
    ok_shape = True
    for i, e in enumerate(entries, 1):
        if not isinstance(e, dict) or set(e.keys()) != set(ENTRY_KEYS):
            fixes.append("FIX: entry " + str(i) + " must have exactly the keys " + ", ".join(ENTRY_KEYS) + ".")
            ok_shape = False
            continue
        if not isinstance(e["text"], str):
            fixes.append("FIX: entry " + str(i) + " text must be a string.")
            ok_shape = False
            continue
        if text_in is not None and e["text"] not in text_in:
            fixes.append("FIX: entry " + str(i) + " text is not copied exactly from the notes.")
        cat, st, doc, dec = e["category"], e["status"], e["document"], e["decision"]
        if cat not in DOC_OF:
            fixes.append("FIX: entry " + str(i) + " category must be one of: " + ", ".join(DOC_OF) + ".")
            ok_shape = False
            continue
        if st not in DECISION:
            fixes.append("FIX: entry " + str(i) + " status must be confirmed or draft.")
            ok_shape = False
            continue
        if doc != DOC_OF[cat]:
            fixes.append("FIX: entry " + str(i) + " document for category " + cat + " must be " + DOC_OF[cat] + ".")
        if dec != DECISION[st]:
            fixes.append("FIX: entry " + str(i) + " decision for status " + st + " must be " + DECISION[st] + ".")
        d = DOC_OF[cat]
        seen[d] += 1
        if not _is_int(e["seq"]) or e["seq"] != seen[d]:
            fixes.append("FIX: entry " + str(i) + " seq must be the integer " + str(seen[d]) + " (count of " + d + " entries so far).")
        if DECISION[st] == "hold_for_review":
            held += 1
    if ok_shape:
        want = {
            "design_count": seen["design_specification"],
            "install_count": seen["installation_instructions"],
            "info_count": seen["system_information"],
            "held_count": held,
        }
        for k, v in want.items():
            if _is_int(obj[k]) and obj[k] != v:
                fixes.append("FIX: " + k + " should be " + str(v) + ".")
    return fixes


def _diff(a: Any, b: Any, path: str) -> list[str]:
    """Strict structural comparison; returns paths that differ."""
    if isinstance(b, bool) or isinstance(a, bool):
        return [] if (isinstance(a, bool) and isinstance(b, bool) and a == b) else [path]
    if isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            return [path]
        out: list[str] = []
        for k in b:
            out += _diff(a[k], b[k], path + "." + k)
        return out
    if isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            return [path]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += _diff(x, y, path + "[" + str(i) + "]")
        return out
    if isinstance(b, str):
        return [] if (isinstance(a, str) and a == b) else [path]
    if isinstance(b, int):
        return [] if (_is_int(a) and a == b) else [path]
    if isinstance(b, float):
        ok = isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) < 1e-9
        return [] if ok else [path]
    return [] if a == b else [path]


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    bad = _diff(obj, expected, "answer")
    for p in bad[:5]:
        errors.append("FAIL: " + p + " does not match the expected value.")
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
