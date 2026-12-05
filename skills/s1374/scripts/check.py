#!/usr/bin/env python3
"""Two-layer checker for s1374 (prepress page make-up).

Layer 1 (runtime): sees only input and output; returns FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIT = ("as_requested", "reduced", "set_to_minimum")
TOP = ("job_name", "page_count", "text_width_pt", "blocks")
BK = ("text", "size_pt", "lines", "page", "x_pt", "y_pt", "fit")
INTS = ("size_pt", "lines", "page", "x_pt", "y_pt")


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("```"):
        return None, "FIX: Do not wrap the answer in ``` fences; output only the JSON object."
    try:
        return json.loads(s), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (" + str(exc)[:60] + "). Output only the JSON object."


def _shape(obj: Any, case_input: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be one JSON object."]
    if set(obj.keys()) != set(TOP):
        fixes.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP) + ".")
        return fixes
    if not isinstance(obj["job_name"], str):
        fixes.append("FIX: job_name must be a string.")
    if not _isint(obj["page_count"]) or obj["page_count"] < 1:
        fixes.append("FIX: page_count must be a whole number of at least 1.")
    if not _isint(obj["text_width_pt"]) or obj["text_width_pt"] < 1:
        fixes.append("FIX: text_width_pt must be a whole number (page width - left margin - right margin).")
    blocks = obj["blocks"]
    if not isinstance(blocks, list) or not blocks:
        fixes.append("FIX: blocks must be a non-empty list with one entry per sheet row.")
        return fixes
    text = case_input if isinstance(case_input, str) else None
    if text is not None and isinstance(obj["job_name"], str) and obj["job_name"] not in text:
        fixes.append("FIX: job_name must be copied exactly from the job ticket header.")
    last_page = 0
    last_y = None
    maxpage = 0
    for i, b in enumerate(blocks):
        tag = "blocks[" + str(i) + "]"
        if not isinstance(b, dict) or set(b.keys()) != set(BK):
            fixes.append("FIX: " + tag + " must have exactly the keys: " + ", ".join(BK) + ".")
            continue
        if not isinstance(b["text"], str):
            fixes.append("FIX: " + tag + ".text must be a string.")
        elif text is not None and b["text"] not in text:
            fixes.append("FIX: " + tag + ".text must be copied character for character from the sheet.")
        bad = False
        for k in INTS:
            if not _isint(b[k]):
                fixes.append("FIX: " + tag + "." + k + " must be a whole number.")
                bad = True
        if b["fit"] not in FIT:
            fixes.append("FIX: " + tag + ".fit must be one of " + ", ".join(FIT) + ".")
        if bad:
            continue
        if b["size_pt"] < 1 or b["lines"] < 1 or b["page"] < 1:
            fixes.append("FIX: " + tag + " size_pt, lines and page must be at least 1.")
            continue
        if i == 0 and b["page"] != 1:
            fixes.append("FIX: The first block must be on page 1.")
        if b["page"] < last_page:
            fixes.append("FIX: Pages must never go down (" + tag + ").")
        elif b["page"] > last_page + 1 and i > 0:
            fixes.append("FIX: A page number was skipped at " + tag + ".")
        if b["page"] == last_page and last_y is not None and b["y_pt"] <= last_y:
            fixes.append("FIX: y_pt must increase down the page (" + tag + ").")
        last_page = b["page"]
        last_y = b["y_pt"]
        maxpage = max(maxpage, b["page"])
    if _isint(obj["page_count"]) and maxpage and obj["page_count"] != maxpage:
        fixes.append("FIX: page_count must equal the page number of the last block.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    return _shape(obj, case_input)


def _eq(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 6:
        return
    if isinstance(b, bool):
        if not (isinstance(a, bool) and a == b):
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(b, int):
        if not _isint(a) or int(a) != b:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-6:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            errs.append("FAIL: " + path + " has the wrong keys.")
            return
        for k in b:
            _eq(a[k], b[k], path + "." + k, errs)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append("FAIL: " + path + " has the wrong length.")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _eq(x, y, path + "[" + str(i) + "]", errs)
    else:
        if a != b:
            errs.append("FAIL: " + path + " is wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    obj, err = _parse(output)
    if err or obj is None:
        return errors or ["FAIL: unreadable output."]
    if "expected" in case:
        _eq(obj, case["expected"], "answer", errors)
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
