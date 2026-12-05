#!/usr/bin/env python3
"""Two-layer checker for s0745 (design archive intake decisions)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ["archive", "keep_active", "delete", "hold_for_rights"]
FOLDERS = ["finals", "photos", "source_files", "none"]
TOP_KEYS = ["files", "archived_count", "deleted_count", "held_count", "kept_active_count"]
ENTRY_KEYS = ["file_name", "action", "folder"]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception:
        return None, "FIX: Output must be one JSON object only (no ``` fences, no extra words)."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output.strip())
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Remove extra key '{k}'.")
    if fixes:
        return fixes
    files = obj["files"]
    if not isinstance(files, list) or not files:
        return ["FIX: 'files' must be a non-empty list with one entry per register row."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    tally = {a: 0 for a in ACTIONS}
    for i, e in enumerate(files):
        if not isinstance(e, dict):
            fixes.append(f"FIX: files[{i}] must be an object.")
            continue
        for k in ENTRY_KEYS:
            if k not in e:
                fixes.append(f"FIX: files[{i}] is missing '{k}'.")
        for k in e:
            if k not in ENTRY_KEYS:
                fixes.append(f"FIX: files[{i}] has extra key '{k}'.")
        if any(k not in e for k in ENTRY_KEYS):
            continue
        if not isinstance(e["file_name"], str) or e["file_name"] not in text:
            fixes.append(f"FIX: files[{i}].file_name must be copied exactly from the register.")
        if e["action"] not in ACTIONS:
            fixes.append(f"FIX: files[{i}].action must be one of {ACTIONS}.")
            continue
        if e["folder"] not in FOLDERS:
            fixes.append(f"FIX: files[{i}].folder must be one of {FOLDERS}.")
            continue
        tally[e["action"]] += 1
        if e["action"] == "archive" and e["folder"] == "none":
            fixes.append(f"FIX: files[{i}] is archived, so folder must be finals, photos or source_files.")
        if e["action"] != "archive" and e["folder"] != "none":
            fixes.append(f"FIX: files[{i}] is not archived, so folder must be none.")
    for key in TOP_KEYS[1:]:
        if not _is_int(obj[key]):
            if isinstance(obj[key], float) and obj[key] == int(obj[key]):
                continue
            fixes.append(f"FIX: '{key}' must be an integer.")
    if not fixes:
        want = {
            "archived_count": tally["archive"],
            "deleted_count": tally["delete"],
            "held_count": tally["hold_for_rights"],
            "kept_active_count": tally["keep_active"],
        }
        for key, val in want.items():
            if obj[key] != val:
                fixes.append(f"FIX: '{key}' should be {val} (count the actions in 'files').")
    return fixes


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        for k in exp:
            if k not in got:
                errs.append(f"FAIL: {path}.{k} missing.")
            else:
                _compare(exp[k], got[k], f"{path}.{k}", errs)
        for k in got:
            if k not in exp:
                errs.append(f"FAIL: {path}.{k} unexpected.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _compare(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            errs.append(f"FAIL: {path} must be a number.")
        elif abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj, err = _parse(output.strip() if isinstance(output, str) else "")
    if err:
        if not errors:
            errors.append(err)
        return errors
    _compare(expected, obj, "$", errors)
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
