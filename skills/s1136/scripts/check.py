#!/usr/bin/env python3
"""Two-layer checker for s1136 (file conversion job ticket)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TARGETS = ["pdf_x1a", "tiff", "pdf_web", "jpg", "png", "svg"]
COLORS = ["convert_to_cmyk", "convert_to_rgb", "keep_mode"]
RESS = ["ok", "flag_low_res", "downsample_to_72", "not_applicable"]
STATUSES = ["ready", "hold_for_new_art"]
PRINT_TARGETS = {"pdf_x1a", "tiff"}
WEB_TARGETS = {"pdf_web", "jpg", "png", "svg"}


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        lines = lines[1:]
        while lines and lines[-1].strip() == "```":
            lines.pop()
        text = "\n".join(lines).strip()
    return json.loads(text)


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    want = {"job_name", "files", "job_status"}
    if set(obj.keys()) != want:
        fixes.append("FIX: Top-level keys must be exactly job_name, files, job_status.")
        return fixes
    if not isinstance(obj["job_name"], str):
        fixes.append("FIX: job_name must be a string.")
    if obj["job_status"] not in STATUSES or not isinstance(obj["job_status"], str):
        fixes.append("FIX: job_status must be ready or hold_for_new_art.")
    files = obj["files"]
    if not isinstance(files, list) or not files:
        fixes.append("FIX: files must be a non-empty list.")
        return fixes
    for i, f in enumerate(files):
        tag = f"files[{i}]"
        if not isinstance(f, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        if set(f.keys()) != {"file_name", "target_format", "color_action", "resolution_action"}:
            fixes.append(f"FIX: {tag} keys must be exactly file_name, target_format, color_action, resolution_action.")
            continue
        if not isinstance(f["file_name"], str):
            fixes.append(f"FIX: {tag}.file_name must be a string.")
        for key, allowed in (("target_format", TARGETS), ("color_action", COLORS), ("resolution_action", RESS)):
            v = f[key]
            if not isinstance(v, str) or v not in allowed:
                fixes.append(f"FIX: {tag}.{key} must be one of {', '.join(allowed)}.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Print only the JSON object, no extra text."]
    fixes = _shape(obj)
    if fixes:
        return fixes
    files = obj["files"]
    if isinstance(case_input, str):
        if obj["job_name"] not in case_input:
            fixes.append("FIX: job_name must be copied exactly from the ticket.")
        for i, f in enumerate(files):
            if f["file_name"] not in case_input:
                fixes.append(f"FIX: files[{i}].file_name must be copied exactly from the ticket.")
    targets = [f["target_format"] for f in files]
    n_print = sum(1 for t in targets if t in PRINT_TARGETS)
    n_web = sum(1 for t in targets if t in WEB_TARGETS)
    if n_print and n_web:
        fixes.append("FIX: All files go to one destination; do not mix print formats (pdf_x1a, tiff) with web formats.")
    for i, f in enumerate(files):
        t = f["target_format"]
        if t in PRINT_TARGETS:
            if f["color_action"] == "convert_to_rgb":
                fixes.append(f"FIX: files[{i}] is for print; color_action cannot be convert_to_rgb.")
            if f["resolution_action"] == "downsample_to_72":
                fixes.append(f"FIX: files[{i}] is for print; resolution_action cannot be downsample_to_72.")
        else:
            if f["color_action"] == "convert_to_cmyk":
                fixes.append(f"FIX: files[{i}] is for web; color_action cannot be convert_to_cmyk.")
            if f["resolution_action"] == "flag_low_res":
                fixes.append(f"FIX: files[{i}] is for web; resolution_action cannot be flag_low_res.")
    hold = any(f["resolution_action"] == "flag_low_res" for f in files)
    want = "hold_for_new_art" if hold else "ready"
    if obj["job_status"] != want:
        fixes.append(f"FIX: job_status must be {want} (hold_for_new_art only if some file is flag_low_res).")
    return fixes


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _eq(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append(f"FAIL: {path} should be a list.")
            return
        if len(exp) != len(got):
            errs.append(f"FAIL: {path} has {len(got)} items, expected {len(exp)}.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _eq(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}, got {got!r}.")
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    else:
        errs.append(f"FAIL: {path} has unsupported expected type.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = _parse(output)
    errs: list[str] = []
    _eq(expected, got, "answer", errs)
    return errs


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
