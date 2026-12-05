#!/usr/bin/env python3
"""Two-layer checker for the robot program/parameter backup record (s0427)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

PROGRAM_EXT = {"TP", "LS", "SRC", "MOD", "JBI", "PRG"}
PARAM_EXT = {"SV", "VR", "IO", "DT", "CFG", "PRM"}
KEYS = ["robot", "backup_date", "mode", "files", "programs_copied", "parameters_copied",
        "files_copied", "total_copy_kb", "space", "old_sets", "next_backup_due"]
INT_KEYS = ["programs_copied", "parameters_copied", "files_copied", "total_copy_kb"]


def _category(name: str) -> str:
    n = name.strip()
    e = n.rsplit(".", 1)[1].strip().upper() if "." in n else ""
    if e in PROGRAM_EXT:
        return "program"
    if e in PARAM_EXT:
        return "parameter"
    return "other"


def _parse(output: str):
    s = output.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", s, re.S)
    if m:
        s = m.group(1)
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


def _is_date(v: Any) -> bool:
    if not isinstance(v, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", v):
        return False
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        return False
    return True


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Answer with one JSON object."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    obj, err = _parse(output)
    if obj is None and err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Give only one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing:
        return fixes
    if not isinstance(obj["robot"], str):
        fixes.append("FIX: robot must be a string.")
    elif obj["robot"] not in text:
        fixes.append("FIX: robot must be copied exactly from the request header.")
    for k in ("backup_date", "next_backup_due"):
        if not _is_date(obj[k]):
            fixes.append("FIX: " + k + " must be a valid date written YYYY-MM-DD.")
    if _is_date(obj["backup_date"]):
        if obj["backup_date"] not in text:
            fixes.append("FIX: backup_date must be the run date written in the request.")
        if _is_date(obj["next_backup_due"]) and obj["next_backup_due"] <= obj["backup_date"]:
            fixes.append("FIX: next_backup_due must be later than backup_date (run date + interval days).")
    if obj["mode"] not in ("full", "incremental"):
        fixes.append("FIX: mode must be full or incremental.")
    if obj["space"] not in ("fits", "too_large"):
        fixes.append("FIX: space must be fits or too_large.")
    for k in INT_KEYS:
        if not _is_int(obj[k]):
            fixes.append("FIX: " + k + " must be a whole number (digits only).")
        elif obj[k] < 0:
            fixes.append("FIX: " + k + " must not be negative.")
    if not isinstance(obj["files"], list):
        fixes.append("FIX: files must be a list.")
        return fixes
    if not isinstance(obj["old_sets"], list):
        fixes.append("FIX: old_sets must be a list.")
        return fixes
    progs = params = 0
    for i, f in enumerate(obj["files"]):
        tag = "files[" + str(i) + "]"
        if not isinstance(f, dict) or set(f.keys()) != {"name", "category", "action"}:
            fixes.append("FIX: " + tag + " must have exactly name, category, action.")
            continue
        name, cat, act = f["name"], f["category"], f["action"]
        if not isinstance(name, str) or name not in text:
            fixes.append("FIX: " + tag + " name must be copied exactly from the file list.")
            continue
        if cat not in ("program", "parameter", "other"):
            fixes.append("FIX: " + tag + " category must be program, parameter or other.")
            continue
        if act not in ("copy", "skip_unchanged", "exclude"):
            fixes.append("FIX: " + tag + " action must be copy, skip_unchanged or exclude.")
            continue
        want = _category(name)
        if cat != want:
            fixes.append("FIX: " + name + " has category " + want + " by its extension (after the last dot), not " + cat + ".")
        if cat == "other" and act != "exclude":
            fixes.append("FIX: " + name + " is category other, so its action must be exclude.")
        if cat != "other" and act == "exclude":
            fixes.append("FIX: " + name + " is a program/parameter file, so it is not excluded.")
        if obj["mode"] == "full" and act == "skip_unchanged":
            fixes.append("FIX: In full mode no file is skip_unchanged (" + name + ").")
        if act == "copy":
            if cat == "program":
                progs += 1
            elif cat == "parameter":
                params += 1
    if not fixes:
        if obj["programs_copied"] != progs:
            fixes.append("FIX: programs_copied must equal the number of program entries with action copy (" + str(progs) + ").")
        if obj["parameters_copied"] != params:
            fixes.append("FIX: parameters_copied must equal the number of parameter entries with action copy (" + str(params) + ").")
        if obj["files_copied"] != progs + params:
            fixes.append("FIX: files_copied must equal programs_copied + parameters_copied (" + str(progs + params) + ").")
    for i, s in enumerate(obj["old_sets"]):
        tag = "old_sets[" + str(i) + "]"
        if not isinstance(s, dict) or set(s.keys()) != {"name", "decision"}:
            fixes.append("FIX: " + tag + " must have exactly name and decision.")
            continue
        if not isinstance(s["name"], str) or s["name"] not in text:
            fixes.append("FIX: " + tag + " name must be copied exactly from the existing backup sets.")
        if s["decision"] not in ("keep", "delete"):
            fixes.append("FIX: " + tag + " decision must be keep or delete.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: " + path + " differs.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: " + path + " expected " + str(exp) + ".")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: " + path + " expected " + json.dumps(exp) + ".")
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: " + path + " keys differ.")
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: " + path + " list length differs.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, path + "[" + str(i) + "]", errs)
    else:
        if got != exp:
            errs.append("FAIL: " + path + " differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    expected = case.get("expected")
    if obj is None:
        errors.append("FAIL: output is not parseable JSON.")
        return errors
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
