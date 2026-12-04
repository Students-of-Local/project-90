#!/usr/bin/env python3
"""Two-layer checker for s0285 (system documentation sorter)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SECTIONS = ("design_specification", "installation_instruction", "system_information")
TOP_KEYS = {"system_name", "entries", "design_count", "install_count", "info_count"}
ENTRY_KEYS = {"text", "section", "step_no"}


def _parse(output: str) -> tuple[Any, str | None]:
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty. Reply with one JSON object."
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", s, re.DOTALL)
    if m:
        s = m.group(1)
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only one JSON object, no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    keys = set(obj.keys())
    for k in sorted(TOP_KEYS - keys):
        fixes.append(f"FIX: Missing key '{k}'.")
    for k in sorted(keys - TOP_KEYS):
        fixes.append(f"FIX: Remove extra key '{k}'.")
    if fixes:
        return fixes
    src = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if not isinstance(obj["system_name"], str):
        fixes.append("FIX: system_name must be a string.")
    elif obj["system_name"] not in src:
        fixes.append("FIX: system_name must be copied exactly from the input heading.")
    for k in ("design_count", "install_count", "info_count"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append(f"FIX: {k} must be a whole number written as a JSON integer.")
    entries = obj["entries"]
    if not isinstance(entries, list):
        fixes.append("FIX: entries must be a list.")
        return fixes
    counter = 0
    counts = {s: 0 for s in SECTIONS}
    for i, e in enumerate(entries, 1):
        if not isinstance(e, dict):
            fixes.append(f"FIX: Entry {i} must be an object.")
            continue
        if set(e.keys()) != ENTRY_KEYS:
            fixes.append(f"FIX: Entry {i} must have exactly the keys text, section, step_no.")
            continue
        if not isinstance(e["text"], str) or e["text"] not in src:
            fixes.append(f"FIX: Entry {i} text must be copied exactly from one input line (without the label).")
        sec = e["section"]
        if sec not in SECTIONS:
            fixes.append(f"FIX: Entry {i} section must be one of {', '.join(SECTIONS)}.")
            continue
        counts[sec] += 1
        if not _is_int(e["step_no"]):
            fixes.append(f"FIX: Entry {i} step_no must be a JSON integer.")
            continue
        if sec == "installation_instruction":
            counter += 1
            if int(e["step_no"]) != counter:
                fixes.append(f"FIX: Entry {i} step_no must be {counter} (count install entries in input order).")
        elif int(e["step_no"]) != 0:
            fixes.append(f"FIX: Entry {i} step_no must be 0 because it is not an installation_instruction.")
    if not fixes:
        if _is_int(obj["design_count"]) and int(obj["design_count"]) != counts["design_specification"]:
            fixes.append(f"FIX: design_count must be {counts['design_specification']}.")
        if _is_int(obj["install_count"]) and int(obj["install_count"]) != counts["installation_instruction"]:
            fixes.append(f"FIX: install_count must be {counts['installation_instruction']}.")
        if _is_int(obj["info_count"]) and int(obj["info_count"]) != counts["system_information"]:
            fixes.append(f"FIX: info_count must be {counts['system_information']}.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append(f"FAIL: {path} has wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not (_is_int(got) and int(got) == exp):
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} mismatch.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    if isinstance(expected, dict) and "entries" not in expected and isinstance(expected.get("answer"), dict):
        expected = expected["answer"]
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
