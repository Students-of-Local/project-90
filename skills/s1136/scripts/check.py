#!/usr/bin/env python3
"""Two-layer checker for s1136 (file conversion plan for print or web).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus strict comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ("convert", "keep")
TOOLS = ("indesign", "photoshop", "illustrator", "acrobat", "word", "none")
FORMAT_SETTINGS = {
    "pdf_x1a": ("cmyk", "ppi_300"),
    "tiff": ("cmyk", "ppi_300"),
    "eps": ("cmyk", "vector"),
    "pdf_web": ("rgb", "ppi_72"),
    "jpeg": ("rgb", "ppi_72"),
    "png": ("rgb", "ppi_72"),
    "svg": ("rgb", "vector"),
}
KEEPABLE = ("tiff", "jpeg", "png", "svg", "eps")
COLORS = ("cmyk", "rgb")
RESOLUTIONS = ("ppi_300", "ppi_72", "vector")
TOP_KEYS = ("job_number", "files", "conversions_needed")
FILE_KEYS = ("name", "action", "tool", "target_format", "color_mode", "resolution")


def _parse(output: str) -> Any:
    text = output.strip()
    if text.startswith("```") and text.endswith("```"):
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    return json.loads(text)


def _whole_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _enum(item: dict, key: str, allowed: tuple, tag: str, fixes: list[str]) -> Any:
    v = item.get(key)
    if not isinstance(v, str) or v not in allowed:
        fixes.append("FIX: %s.%s must be one of %s." % (tag, key, ", ".join(allowed)))
        return None
    return v


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        data = _parse(output)
    except ValueError:
        return ["FIX: Output is not valid JSON. Reply with exactly one JSON object, no fences, no extra text."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object with keys job_number, files, conversions_needed."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    fixes: list[str] = []
    for k in TOP_KEYS:
        if k not in data:
            fixes.append("FIX: Missing key %s." % k)
    for k in data:
        if k not in TOP_KEYS:
            fixes.append("FIX: Remove unknown key %s." % k)
    jn = data.get("job_number")
    if "job_number" in data:
        if not isinstance(jn, str):
            fixes.append("FIX: job_number must be a string.")
        elif jn not in text:
            fixes.append("FIX: job_number must be copied exactly from the ticket.")
    files = data.get("files")
    converts = 0
    if "files" in data:
        if not isinstance(files, list) or not files:
            fixes.append("FIX: files must be a non-empty array with one entry per file on the ticket.")
            files = []
        for i, item in enumerate(files, 1):
            tag = "files[%d]" % i
            if not isinstance(item, dict):
                fixes.append("FIX: %s must be an object." % tag)
                continue
            for k in FILE_KEYS:
                if k not in item:
                    fixes.append("FIX: %s is missing key %s." % (tag, k))
            for k in item:
                if k not in FILE_KEYS:
                    fixes.append("FIX: %s has unknown key %s." % (tag, k))
            name = item.get("name")
            if not isinstance(name, str):
                fixes.append("FIX: %s.name must be a string copied from the ticket." % tag)
            elif name not in text:
                fixes.append("FIX: %s.name '%s' is not on the ticket; copy it character for character." % (tag, name))
            action = _enum(item, "action", ACTIONS, tag, fixes)
            tool = _enum(item, "tool", TOOLS, tag, fixes)
            tf = _enum(item, "target_format", tuple(FORMAT_SETTINGS), tag, fixes)
            color = _enum(item, "color_mode", COLORS, tag, fixes)
            res = _enum(item, "resolution", RESOLUTIONS, tag, fixes)
            if action == "convert":
                converts += 1
                if tool == "none":
                    fixes.append("FIX: %s is convert, so tool cannot be none." % tag)
            if action == "keep":
                if tool is not None and tool != "none":
                    fixes.append("FIX: %s is keep, so tool must be none." % tag)
                if tf is not None and tf not in KEEPABLE:
                    fixes.append("FIX: %s cannot be keep with target_format %s; pdf targets always need conversion." % (tag, tf))
            if tf is not None:
                want_color, want_res = FORMAT_SETTINGS[tf]
                if color is not None and color != want_color:
                    fixes.append("FIX: %s target_format %s needs color_mode %s." % (tag, tf, want_color))
                if res is not None and res != want_res:
                    fixes.append("FIX: %s target_format %s needs resolution %s." % (tag, tf, want_res))
    if "conversions_needed" in data:
        cn = data["conversions_needed"]
        if not _whole_int(cn):
            fixes.append("FIX: conversions_needed must be a whole number.")
        elif isinstance(files, list) and cn != converts:
            fixes.append("FIX: conversions_needed is %s but %d files have action convert." % (cn, converts))
    return fixes


def _diff(exp: Any, got: Any, path: str) -> list[str]:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            return ["FAIL: %s should be %r." % (path, exp)]
        return []
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            return ["FAIL: %s should be an object." % path]
        out: list[str] = []
        if set(exp) != set(got):
            out.append("FAIL: %s has wrong keys." % path)
        for k in exp:
            if k in got:
                out += _diff(exp[k], got[k], path + "." + str(k))
        return out
    if isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            return ["FAIL: %s should be a list of length %d." % (path, len(exp))]
        out = []
        for i, (e, g) in enumerate(zip(exp, got)):
            out += _diff(e, g, "%s[%d]" % (path, i))
        return out
    if isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            return ["FAIL: %s should be %r." % (path, exp)]
        return []
    if isinstance(exp, int):
        if not _whole_int(got) or int(got) != exp:
            return ["FAIL: %s should be %r." % (path, exp)]
        return []
    if isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            return ["FAIL: %s should be %r." % (path, exp)]
        return []
    if exp is None:
        return [] if got is None else ["FAIL: %s should be null." % path]
    return ["FAIL: %s has unsupported expected type." % path]


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    try:
        data = _parse(output)
    except (ValueError, AttributeError):
        return errors or ["FAIL: Output is not valid JSON."]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    errors = errors + _diff(expected, data, "answer")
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
