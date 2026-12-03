#!/usr/bin/env python3
"""Two-layer checker for s1136 (file conversion plan for print or web)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FORMATS = ["pdf", "tiff", "jpg", "png", "svg"]
COLORS = ["keep", "to_cmyk", "to_rgb"]
STATUSES = ["ok", "low_res", "resample_down"]
KEYS = ["file_name", "target_format", "resolution_ppi", "color_step", "status"]
DOC_OK = {"indd": {"pdf"}, "docx": {"pdf"}, "ai": {"pdf", "svg"}}
RASTER_EXT = {"psd", "tif", "tiff", "jpg", "jpeg", "png", "bmp"}
RASTER_OK = {"tiff", "jpg", "png"}


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with the JSON object."]
    data, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with only one JSON object."]
    if not isinstance(data, dict) or list(data.keys()) != ["files"]:
        return ['FIX: Top level must be an object with exactly one key "files".']
    files = data["files"]
    if not isinstance(files, list) or not files:
        return ['FIX: "files" must be a non-empty list, one object per input file.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for i, item in enumerate(files):
        tag = "files[%d]" % i
        if not isinstance(item, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        missing = [k for k in KEYS if k not in item]
        extra = [k for k in item if k not in KEYS]
        if missing:
            fixes.append("FIX: %s is missing key(s): %s." % (tag, ", ".join(missing)))
        if extra:
            fixes.append("FIX: %s has unknown key(s): %s." % (tag, ", ".join(extra)))
        if missing or extra:
            continue
        name = item["file_name"]
        if not isinstance(name, str) or not name:
            fixes.append("FIX: %s file_name must be text copied from the input." % tag)
            name = ""
        elif name not in text:
            fixes.append("FIX: %s file_name '%s' is not in the input. Copy it character for character." % (tag, name))
        fmt = item["target_format"]
        if fmt not in FORMATS or not isinstance(fmt, str):
            fixes.append("FIX: %s target_format must be one of %s." % (tag, ", ".join(FORMATS)))
            fmt = None
        ppi = item["resolution_ppi"]
        if not _is_int(ppi) or int(ppi) not in (72, 300):
            fixes.append("FIX: %s resolution_ppi must be the integer 300 (print) or 72 (web)." % tag)
            ppi = None
        else:
            ppi = int(ppi)
        step = item["color_step"]
        if not isinstance(step, str) or step not in COLORS:
            fixes.append("FIX: %s color_step must be one of %s." % (tag, ", ".join(COLORS)))
            step = None
        status = item["status"]
        if not isinstance(status, str) or status not in STATUSES:
            fixes.append("FIX: %s status must be one of %s." % (tag, ", ".join(STATUSES)))
            status = None
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if fmt is not None:
            if ext in DOC_OK and fmt not in DOC_OK[ext]:
                fixes.append("FIX: %s a .%s file cannot become %s; use the table." % (tag, ext, fmt))
            if ext in RASTER_EXT and fmt not in RASTER_OK:
                fixes.append("FIX: %s a .%s file cannot become %s; use the table." % (tag, ext, fmt))
        if ppi is not None and fmt is not None:
            if ppi == 300 and fmt not in ("pdf", "tiff"):
                fixes.append("FIX: %s print (300 ppi) targets are only pdf or tiff." % tag)
            if ppi == 72 and fmt == "tiff":
                fixes.append("FIX: %s web (72 ppi) never uses tiff." % tag)
        if ppi is not None and step is not None:
            if ppi == 300 and step == "to_rgb":
                fixes.append("FIX: %s print needs CMYK, so color_step cannot be to_rgb." % tag)
            if ppi == 72 and step == "to_cmyk":
                fixes.append("FIX: %s web needs RGB, so color_step cannot be to_cmyk." % tag)
        if ppi is not None and status is not None:
            if status == "low_res" and ppi != 300:
                fixes.append("FIX: %s low_res only applies to print (300 ppi)." % tag)
            if status == "resample_down" and ppi != 72:
                fixes.append("FIX: %s resample_down only applies to web (72 ppi)." % tag)
        if status in ("low_res", "resample_down") and ext in DOC_OK:
            fixes.append("FIX: %s indd, ai and docx files are always status ok." % tag)
    return fixes


def _cmp(path: str, exp: Any, got: Any, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s expected a list of %d items." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp("%s[%d]" % (path, i), e, g, errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s keys differ from expected." % path)
            return
        for k in exp:
            _cmp(path + "." + k, exp[k], got[k], errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: %s expected null." % path)
    else:
        errs.append("FAIL: %s unsupported expected type." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    if errors:
        return errors
    data, err = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _cmp("$", expected, data, errors)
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
