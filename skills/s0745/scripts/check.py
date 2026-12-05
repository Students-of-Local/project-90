#!/usr/bin/env python3
"""Two-layer checker for s0745 (design archive decisions).

Layer 1 (runtime): sees only the input text and the answer.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PHOTO_EXT = {"jpg", "jpeg", "cr2", "nef", "raw", "heic"}
IMAGE_EXT = {"png", "svg", "gif", "tif", "tiff", "eps", "bmp"}
WORK_EXT = {"ai", "psd", "indd", "pdf", "fig", "sketch"}
CLASSES = ["photo", "image", "work_product", "other"]
ACTIONS = ["remove_duplicate", "keep_active", "archive_restricted", "purge", "archive"]
TOP_KEYS = ["studio", "items", "archived_count", "purged_count",
            "duplicate_count", "active_count"]
ITEM_KEYS = ["file_name", "asset_class", "action"]
FENCE = "`" * 3


def _class_of(name: str) -> str:
    if "." not in name:
        return "other"
    ext = name.rsplit(".", 1)[1].strip().lower()
    if ext in PHOTO_EXT:
        return "photo"
    if ext in IMAGE_EXT:
        return "image"
    if ext in WORK_EXT:
        return "work_product"
    return "other"


def _parse(output: str):
    text = output.strip()
    if text.startswith(FENCE):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == FENCE:
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Answer with one JSON object."]
    try:
        data = _parse(output)
    except ValueError:
        return ["FIX: Output is not valid JSON. Give one JSON object only, no extra words."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object, not a list or a single value."]
    missing = [k for k in TOP_KEYS if k not in data]
    extra = [k for k in data if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if fixes:
        return fixes

    if isinstance(case_input, str):
        haystack = case_input
    else:
        haystack = json.dumps(case_input)

    if not isinstance(data["studio"], str):
        fixes.append("FIX: studio must be text.")
    elif data["studio"] not in haystack:
        fixes.append("FIX: studio must be copied exactly from the log heading.")

    items = data["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list with one entry per log row.")
        return fixes

    tally = {name: 0 for name in ACTIONS}
    for pos, entry in enumerate(items, start=1):
        if not isinstance(entry, dict):
            fixes.append("FIX: items entry %d must be an object." % pos)
            continue
        if sorted(entry.keys()) != sorted(ITEM_KEYS):
            fixes.append("FIX: items entry %d must have exactly file_name, asset_class, action." % pos)
            continue
        name = entry["file_name"]
        if not isinstance(name, str):
            fixes.append("FIX: items entry %d file_name must be text." % pos)
            continue
        if name not in haystack:
            fixes.append("FIX: items entry %d file_name '%s' is not in the log; copy it exactly." % (pos, name))
        if entry["asset_class"] not in CLASSES:
            fixes.append("FIX: items entry %d asset_class must be one of photo, image, work_product, other." % pos)
        elif entry["asset_class"] != _class_of(name):
            fixes.append("FIX: items entry %d (%s) asset_class should be %s from its extension." % (pos, name, _class_of(name)))
        if entry["action"] not in ACTIONS:
            fixes.append("FIX: items entry %d action must be one of " % pos + ", ".join(ACTIONS) + ".")
        else:
            tally[entry["action"]] += 1

    expected_counts = {
        "archived_count": tally["archive"] + tally["archive_restricted"],
        "purged_count": tally["purge"],
        "duplicate_count": tally["remove_duplicate"],
        "active_count": tally["keep_active"],
    }
    for key, want in expected_counts.items():
        value = data[key]
        ok = _is_int(value) or (isinstance(value, float) and value.is_integer())
        if not ok:
            fixes.append("FIX: %s must be a whole number." % key)
        elif value != want:
            fixes.append("FIX: %s should be %d to match your items list." % (key, want))
    return fixes


def _compare(exp: Any, act: Any, path: str, errors: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errors.append("FAIL: %s should be an object." % path)
            return
        for key in exp:
            if key not in act:
                errors.append("FAIL: %s.%s is missing." % (path, key))
            else:
                _compare(exp[key], act[key], path + "." + key, errors)
        for key in act:
            if key not in exp:
                errors.append("FAIL: %s.%s is not allowed." % (path, key))
    elif isinstance(exp, list):
        if not isinstance(act, list):
            errors.append("FAIL: %s should be a list." % path)
            return
        if len(exp) != len(act):
            errors.append("FAIL: %s has %d entries, expected %d." % (path, len(act), len(exp)))
            return
        for idx, (e_item, a_item) in enumerate(zip(exp, act)):
            _compare(e_item, a_item, "%s[%d]" % (path, idx), errors)
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errors.append("FAIL: %s differs." % path)
    elif isinstance(exp, int):
        if isinstance(act, bool):
            errors.append("FAIL: %s has the wrong type." % path)
        elif isinstance(act, int):
            if act != exp:
                errors.append("FAIL: %s is %s, expected %s." % (path, act, exp))
        elif isinstance(act, float) and act.is_integer():
            if int(act) != exp:
                errors.append("FAIL: %s is %s, expected %s." % (path, act, exp))
        else:
            errors.append("FAIL: %s has the wrong type." % path)
    elif isinstance(exp, float):
        if isinstance(act, bool) or not isinstance(act, (int, float)):
            errors.append("FAIL: %s has the wrong type." % path)
        elif abs(act - exp) > 1e-9:
            errors.append("FAIL: %s is %s, expected %s." % (path, act, exp))
    elif isinstance(exp, str):
        if not isinstance(act, str):
            errors.append("FAIL: %s has the wrong type." % path)
        elif act != exp:
            errors.append("FAIL: %s is '%s', expected '%s'." % (path, act, exp))
    else:
        if act != exp:
            errors.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    try:
        data = _parse(output)
    except ValueError:
        return errors or ["FAIL: output is not valid JSON."]
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    _compare(expected, data, "answer", errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    if args.phase == "runtime":
        issues = check_runtime(case["input"], output)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
