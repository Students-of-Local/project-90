#!/usr/bin/env python3
"""Two-layer checker for s0772 (patient profile medication list).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): structure checks + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["patient_name", "date_of_birth", "profile_action", "medications", "active_count"]
ACTIONS = ("create", "update")
DECISIONS = ("add", "keep", "remove", "skip")

LIST_CUES = {
    "yes": ["on current profile", "already listed"],
    "no": ["missing from profile", "not yet listed"],
}
ACT_CUES = {
    "new_rx": ["new rx", "new prescription", "refill filled"],
    "stop": ["discontinued", "d/c", "stopped by prescriber"],
    "no_change": ["no change", "no activity"],
}
RULE = {
    ("yes", "new_rx"): "keep",
    ("no", "new_rx"): "add",
    ("yes", "stop"): "remove",
    ("no", "stop"): "skip",
    ("yes", "no_change"): "keep",
    ("no", "no_change"): "skip",
}


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "Output is empty."
    if text.startswith("```"):
        lines = text.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except ValueError:
        return None, "Output is not valid JSON. Reply with one JSON object only, no extra text."


def _is_whole(v: Any) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    if isinstance(v, float) and not math.isfinite(v):
        return False
    return float(v) == int(v)


def _structure(text: str, data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: The answer must be one JSON object."]
    for k in TOP_KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in data:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    for k in ("patient_name", "date_of_birth"):
        v = data[k]
        if not isinstance(v, str) or not v:
            fixes.append(f"FIX: '{k}' must be a non-empty string copied from the input.")
        elif v not in text:
            fixes.append(f"FIX: '{k}' value '{v}' is not written that way in the input. Copy it exactly.")
    if data["profile_action"] not in ACTIONS:
        fixes.append("FIX: 'profile_action' must be \"create\" or \"update\".")
    meds = data["medications"]
    good_decisions = 0
    if not isinstance(meds, list) or not meds:
        fixes.append("FIX: 'medications' must be a non-empty list.")
    else:
        for i, m in enumerate(meds):
            if not isinstance(m, dict) or set(m.keys()) != {"name", "decision"}:
                fixes.append(f"FIX: medications[{i}] must have exactly the keys 'name' and 'decision'.")
                continue
            if not isinstance(m["name"], str) or m["name"] not in text:
                fixes.append(f"FIX: medications[{i}].name must be copied exactly from the input.")
            if m["decision"] not in DECISIONS:
                fixes.append(f"FIX: medications[{i}].decision must be add, keep, remove or skip.")
            elif m["decision"] in ("add", "keep"):
                good_decisions += 1
    if not _is_whole(data["active_count"]):
        fixes.append("FIX: 'active_count' must be a whole number (not text).")
    elif isinstance(meds, list) and not fixes and int(data["active_count"]) != good_decisions:
        fixes.append(
            f"FIX: 'active_count' is {data['active_count']} but {good_decisions} drugs have decision add or keep. Recount."
        )
    return fixes


def _cats(blob: str, cues: dict[str, list[str]]) -> set[str]:
    return {k for k, v in cues.items() if any(c in blob for c in v)}


def _cue_fixes(text: str, data: dict) -> list[str]:
    fixes: list[str] = []
    lines = text.splitlines()
    for m in data["medications"]:
        name = m["name"]
        hits = [ln for ln in lines if name in ln]
        if len(hits) != 1:
            continue
        blob = hits[0].lower()
        blob = blob.replace("not on current profile", "missing from profile")
        blob = blob.replace("not already listed", "not yet listed")
        lc = _cats(blob, LIST_CUES)
        ac = _cats(blob, ACT_CUES)
        if len(lc) == 1 and len(ac) == 1:
            want = RULE[(next(iter(lc)), next(iter(ac)))]
            if m["decision"] != want:
                fixes.append(
                    f"FIX: For '{name}' the row says {next(iter(lc))}-on-profile / {next(iter(ac))}, so the decision must be '{want}', not '{m['decision']}'."
                )
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return ["FIX: " + err]
    text = _input_text(case_input)
    fixes = _structure(text, data)
    if not fixes:
        fixes = _cue_fixes(text, data)
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not _is_whole(act) or int(act) != exp:
            errs.append(f"FAIL: {path} should be the whole number {exp}.")
    elif isinstance(exp, float):
        if isinstance(act, bool) or not isinstance(act, (int, float)) or not math.isfinite(float(act)) or abs(float(act) - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
        else:
            for i, (e, a) in enumerate(zip(exp, act)):
                _cmp(e, a, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(act, dict) or set(act.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} should have exactly the keys {sorted(exp.keys())}.")
        else:
            for k in exp:
                _cmp(exp[k], act[k], f"{path}.{k}", errs)
    elif exp is None:
        if act is not None:
            errs.append(f"FAIL: {path} should be null.")
    else:
        if act != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return ["FAIL: " + err]
    text = _input_text(case["input"])
    errors = _structure(text, data)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    if isinstance(expected, dict) and "medications" not in expected and isinstance(expected.get("answer"), dict):
        expected = expected["answer"]
    _cmp(expected, data, "answer", errors)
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
