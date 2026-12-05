#!/usr/bin/env python3
"""Two-layer checker for s0723 (video console regulation)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ("raise", "lower", "hold")
CONTROLS = ("brightness", "contrast", "chroma")
TOP_KEYS = {"channel", "black_target_ire", "brightness", "contrast", "chroma", "status"}
TOL = 1e-6


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    text = output.strip()
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        text = text[3:-3]
        if text.lstrip().startswith("json"):
            text = text.lstrip()[4:]
        text = text.strip()
    return json.loads(text)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with exactly one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
        if extra:
            fixes.append("FIX: Remove extra keys: " + ", ".join(extra) + ".")
        return fixes
    ch = obj["channel"]
    if not isinstance(ch, str) or not ch:
        fixes.append("FIX: channel must be the feed name as text.")
    elif isinstance(case_input, (str, dict, list)):
        src = case_input if isinstance(case_input, str) else json.dumps(case_input)
        if ch not in src:
            fixes.append("FIX: channel must be copied exactly from the feed name on the sheet.")
    bt = obj["black_target_ire"]
    if not _is_num(bt):
        fixes.append("FIX: black_target_ire must be a number (7.5 for NTSC, 0.0 for PAL and HD).")
    elif abs(bt - 7.5) > TOL and abs(bt) > TOL:
        fixes.append("FIX: black_target_ire must be 7.5 (525 NTSC) or 0.0 (625 PAL, 1080 HD).")
    holds = 0
    for name in CONTROLS:
        c = obj[name]
        if not isinstance(c, dict) or set(c.keys()) != {"action", "clicks", "new_setting"}:
            fixes.append(f"FIX: {name} must be an object with exactly action, clicks, new_setting.")
            continue
        act = c["action"]
        if act not in ACTIONS or not isinstance(act, str):
            fixes.append(f"FIX: {name}.action must be raise, lower or hold.")
            continue
        if not _is_int(c["clicks"]) or c["clicks"] < 0:
            fixes.append(f"FIX: {name}.clicks must be a whole number 0 or more.")
            continue
        if not _is_int(c["new_setting"]):
            fixes.append(f"FIX: {name}.new_setting must be a whole number.")
            continue
        if act == "hold":
            holds += 1
            if c["clicks"] != 0:
                fixes.append(f"FIX: {name} is hold, so clicks must be 0.")
        elif c["clicks"] < 1:
            fixes.append(f"FIX: {name} is {act}, so clicks must be at least 1.")
    st = obj["status"]
    if st not in ("adjusted", "in_spec") or not isinstance(st, str):
        fixes.append("FIX: status must be adjusted or in_spec.")
    elif not fixes:
        want = "in_spec" if holds == 3 else "adjusted"
        if st != want:
            fixes.append(f"FIX: status must be {want} (in_spec only when all three controls are hold).")
    return fixes


def _cmp(path: str, exp: Any, got: Any, errors: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errors.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errors.append(f"FAIL: {path} keys differ from the expected keys.")
            return
        for k in exp:
            _cmp(f"{path}.{k}" if path else k, exp[k], got[k], errors)
    elif isinstance(exp, bool):
        if got is not exp:
            errors.append(f"FAIL: {path} wrong.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errors.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errors.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if not _is_num(got) or abs(float(got) - exp) > TOL:
            errors.append(f"FAIL: {path} should be {exp}.")
    else:
        if got != exp:
            errors.append(f"FAIL: {path} wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = _parse(output)
    out: list[str] = []
    _cmp("", expected, got, out)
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
