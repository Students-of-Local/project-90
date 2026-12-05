#!/usr/bin/env python3
"""Two-layer checker for s1139: printer transmittal record."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FORMATS = {"PDF/X-1a", "PDF/X-4", "InDesign package", "TIFF set"}
COLORS = {"CMYK", "grayscale", "spot"}
METHODS = {"secure FTP upload", "courier drop-off", "postal mail on disk", "email link"}
KEYS = ["publication_title", "master_file", "format", "page_count", "color_mode",
        "delivery_method", "tracking_required", "transfer_size_mb", "printer_name",
        "printer_contact", "ship_date", "due_date"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {', '.join(extra)}.")
    if obj.get("format") not in FORMATS:
        fixes.append("FIX: format must be one of the allowed master formats.")
    if obj.get("color_mode") not in COLORS:
        fixes.append("FIX: color_mode must be CMYK, grayscale, or spot.")
    if obj.get("delivery_method") not in METHODS:
        fixes.append("FIX: delivery_method must be one of the allowed delivery methods.")
    if not _is_int(obj.get("page_count")):
        fixes.append("FIX: page_count must be a whole-number integer.")
    if not isinstance(obj.get("tracking_required"), bool):
        fixes.append("FIX: tracking_required must be true or false (a JSON boolean).")
    if not isinstance(obj.get("transfer_size_mb"), (int, float)) or isinstance(obj.get("transfer_size_mb"), bool):
        fixes.append("FIX: transfer_size_mb must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool):
            if ov is not ev:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
        elif isinstance(ev, float):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool) or abs(float(ov) - ev) > 1e-6:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
        elif isinstance(ev, int):
            if not _is_int(ov) or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
        else:
            if type(ov) is not str or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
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
