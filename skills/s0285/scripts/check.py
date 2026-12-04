#!/usr/bin/env python3
"""Two-layer checker for s0285 (system documentation from handoff notes)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SECTIONS = ("design_specification", "installation_instruction", "system_information")
TOP_KEYS = ("system_name", "entries", "spec_count", "install_count", "info_count")
ENTRY_KEYS = ("component", "text", "section", "step")


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s)
    except Exception:
        return None


def _int_ok(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _structure_fixes(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object (no fences, no extra text)."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Unknown key '{k}'; remove it.")
    if fixes:
        return fixes
    if not isinstance(obj["system_name"], str):
        fixes.append("FIX: system_name must be a string.")
    for k in ("spec_count", "install_count", "info_count"):
        if not _int_ok(obj[k]) or obj[k] < 0:
            fixes.append(f"FIX: {k} must be a whole number 0 or more.")
    if not isinstance(obj["entries"], list):
        fixes.append("FIX: entries must be a list.")
        return fixes
    tally = {s: 0 for s in SECTIONS}
    steps: list[int] = []
    for n, e in enumerate(obj["entries"], 1):
        if not isinstance(e, dict):
            fixes.append(f"FIX: entry {n} must be an object.")
            continue
        for k in ENTRY_KEYS:
            if k not in e:
                fixes.append(f"FIX: entry {n} is missing '{k}'.")
        for k in e:
            if k not in ENTRY_KEYS:
                fixes.append(f"FIX: entry {n} has unknown key '{k}'.")
        if any(k not in e for k in ENTRY_KEYS):
            continue
        if not isinstance(e["component"], str) or not isinstance(e["text"], str):
            fixes.append(f"FIX: entry {n}: component and text must be strings.")
        if e["section"] not in SECTIONS:
            fixes.append(f"FIX: entry {n}: section must be one of {', '.join(SECTIONS)}.")
            continue
        if not _int_ok(e["step"]) or e["step"] < 0:
            fixes.append(f"FIX: entry {n}: step must be a whole number 0 or more.")
            continue
        tally[e["section"]] += 1
        if e["section"] == "installation_instruction":
            steps.append(int(e["step"]))
        elif int(e["step"]) != 0:
            fixes.append(f"FIX: entry {n}: step must be 0 unless the section is installation_instruction.")
    if not fixes:
        if sorted(steps) != list(range(1, len(steps) + 1)):
            fixes.append("FIX: installation steps must use 1..N exactly once each (smallest log number = step 1).")
        if tally["design_specification"] != obj["spec_count"]:
            fixes.append("FIX: spec_count must equal the number of design_specification entries.")
        if tally["installation_instruction"] != obj["install_count"]:
            fixes.append("FIX: install_count must equal the number of installation_instruction entries.")
        if tally["system_information"] != obj["info_count"]:
            fixes.append("FIX: info_count must equal the number of system_information entries.")
    return fixes


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _input_fixes(case_input: Any, obj: dict) -> list[str]:
    fixes: list[str] = []
    if not isinstance(case_input, str):
        try:
            case_input = json.dumps(case_input)
        except Exception:
            return fixes
    hay = _norm(case_input)
    if _norm(obj["system_name"]) not in hay:
        fixes.append("FIX: system_name must be copied exactly from the notes heading.")
    for n, e in enumerate(obj["entries"], 1):
        if _norm(e["text"]) not in hay:
            fixes.append(f"FIX: entry {n}: text is not copied exactly from the notes.")
        if _norm(e["component"]) not in hay:
            fixes.append(f"FIX: entry {n}: component is not copied exactly from the notes.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output or not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output is not valid JSON. Reply with the JSON object only."]
    fixes = _structure_fixes(obj)
    if fixes:
        return fixes
    return _input_fixes(case_input, obj)


def _same(a: Any, b: Any, path: str, diffs: list[str]) -> None:
    if isinstance(b, dict):
        if not isinstance(a, dict):
            diffs.append(f"FAIL: {path} should be an object.")
            return
        if set(a) != set(b):
            diffs.append(f"FAIL: {path} keys differ.")
            return
        for k in b:
            _same(a[k], b[k], f"{path}.{k}", diffs)
    elif isinstance(b, list):
        if not isinstance(a, list):
            diffs.append(f"FAIL: {path} should be a list.")
            return
        if len(a) != len(b):
            diffs.append(f"FAIL: {path} has {len(a)} items, expected {len(b)}.")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{path}[{i}]", diffs)
    elif isinstance(b, bool):
        if not isinstance(a, bool) or a != b:
            diffs.append(f"FAIL: {path} differs.")
    elif isinstance(b, int):
        if not _int_ok(a) or int(a) != b:
            diffs.append(f"FAIL: {path} differs (expected {b}).")
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            diffs.append(f"FAIL: {path} differs.")
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            diffs.append(f"FAIL: {path} differs (expected {b!r}).")
    else:
        if a != b:
            diffs.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    if not output or not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output is not valid JSON. Reply with the JSON object only."]
    errors = _structure_fixes(obj)
    if errors:
        return errors
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer unreadable."]
    if expected is None:
        return errors
    diffs: list[str] = []
    _same(obj, expected, "answer", diffs)
    return errors + diffs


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
