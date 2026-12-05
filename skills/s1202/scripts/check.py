#!/usr/bin/env python3
"""Two-layer checker for s1202 (material record entry)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

RECORD = ["receiving", "shipping", "production"]
UNITS = ["kg", "lb"]
TYPES = ["raw_material", "component", "finished_goods", "packaging"]
GRADES = ["grade_a", "grade_b", "grade_c"]
STATUS = ["within_limits", "below_min", "above_max"]
DISP = ["accept_all", "partial_accept", "reject_all"]

TOP_KEYS = ["record_type", "document_number", "party", "weight_unit", "lines", "total_counted",
            "total_accepted", "total_weight", "total_value", "lines_out_of_limits"]
LINE_KEYS = ["item_code", "description", "material_type", "quantity_counted", "quantity_rejected",
             "quantity_accepted", "quality_grade", "test_reading", "test_status", "line_weight",
             "line_value", "disposition"]
INT_KEYS = {"quantity_counted", "quantity_rejected", "quantity_accepted", "total_counted",
            "total_accepted", "lines_out_of_limits"}
NUM_KEYS = {"test_reading", "line_weight", "line_value", "total_weight", "total_value"}
ENUMS = {"record_type": RECORD, "weight_unit": UNITS, "material_type": TYPES,
         "quality_grade": GRADES, "test_status": STATUS, "disposition": DISP}
STR_KEYS = {"document_number", "party", "item_code", "description"}


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _int_ok(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    try:
        return json.loads(t), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not one valid JSON object (" + str(exc)[:60] + "). Print only the JSON object."


def _check_obj(obj: Any, keys: list[str], where: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: " + where + " must be a JSON object."]
    missing = [k for k in keys if k not in obj]
    extra = [k for k in obj if k not in keys]
    if missing:
        fixes.append("FIX: " + where + " is missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: " + where + " has unknown keys: " + ", ".join(extra) + ".")
    if fixes:
        return fixes
    for k in keys:
        v = obj[k]
        if k == "lines":
            continue
        if k in INT_KEYS:
            if not _int_ok(v) or v < 0:
                fixes.append("FIX: " + where + " field " + k + " must be a whole number >= 0.")
        elif k in NUM_KEYS:
            if not _is_num(v):
                fixes.append("FIX: " + where + " field " + k + " must be a plain number (no quotes, commas or units).")
        elif k in ENUMS:
            if not isinstance(v, str) or v not in ENUMS[k]:
                fixes.append("FIX: " + where + " field " + k + " must be one of " + ", ".join(ENUMS[k]) + ".")
        elif k in STR_KEYS:
            if not isinstance(v, str) or not v:
                fixes.append("FIX: " + where + " field " + k + " must be a non-empty string.")
    return fixes


def _structure(obj: Any) -> list[str]:
    fixes = _check_obj(obj, TOP_KEYS, "The answer")
    if fixes:
        return fixes
    lines = obj["lines"]
    if not isinstance(lines, list) or not lines:
        return ["FIX: lines must be a non-empty list with one entry per item line."]
    for i, ln in enumerate(lines):
        fixes += _check_obj(ln, LINE_KEYS, "lines[" + str(i) + "]")
    return fixes


def _consistency(obj: dict) -> list[str]:
    fixes: list[str] = []
    sc = sa = out = 0
    sw = sv = 0.0
    for i, ln in enumerate(obj["lines"]):
        tag = "lines[" + str(i) + "]"
        c, r, a = int(ln["quantity_counted"]), int(ln["quantity_rejected"]), int(ln["quantity_accepted"])
        if r > c:
            fixes.append("FIX: " + tag + " rejected is more than counted.")
        if a != c - r:
            fixes.append("FIX: " + tag + " quantity_accepted must be counted minus rejected (" + str(c - r) + ").")
        want = "accept_all" if r == 0 else ("reject_all" if r == c else "partial_accept")
        if ln["disposition"] != want:
            fixes.append("FIX: " + tag + " disposition must be " + want + " (0 rejected = accept_all, all rejected = reject_all, else partial_accept).")
        if ln["test_status"] != "within_limits":
            out += 1
        sc += c
        sa += a
        sw += float(ln["line_weight"])
        sv += float(ln["line_value"])
    if int(obj["total_counted"]) != sc:
        fixes.append("FIX: total_counted must be the sum of quantity_counted (" + str(sc) + ").")
    if int(obj["total_accepted"]) != sa:
        fixes.append("FIX: total_accepted must be the sum of quantity_accepted (" + str(sa) + ").")
    if abs(float(obj["total_weight"]) - sw) > 0.011:
        fixes.append("FIX: total_weight must be the sum of line_weight (" + str(round(sw, 2)) + ").")
    if abs(float(obj["total_value"]) - sv) > 0.011:
        fixes.append("FIX: total_value must be the sum of line_value (" + str(round(sv, 2)) + ").")
    if int(obj["lines_out_of_limits"]) != out:
        fixes.append("FIX: lines_out_of_limits must count lines whose test_status is not within_limits (" + str(out) + ").")
    return fixes


def _tokens(text: str) -> list[float]:
    toks = []
    for t in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?|\.\d+", text):
        try:
            toks.append(float(t.replace(",", "")))
        except ValueError:
            pass
    return toks


def _against_input(case_input: Any, obj: dict) -> list[str]:
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    fixes: list[str] = []
    for k in ("document_number", "party"):
        if obj[k] not in text:
            fixes.append("FIX: " + k + " '" + obj[k] + "' does not appear in the input; copy it exactly.")
    toks = _tokens(text)
    for i, ln in enumerate(obj["lines"]):
        tag = "lines[" + str(i) + "]"
        for k in ("item_code", "description"):
            if ln[k] not in text:
                fixes.append("FIX: " + tag + " " + k + " '" + ln[k] + "' does not appear in the input; copy it exactly.")
        c, a = int(ln["quantity_counted"]), int(ln["quantity_accepted"])
        if c > 0 and not any(abs(t * c - float(ln["line_weight"])) <= 0.0051 for t in toks):
            fixes.append("FIX: " + tag + " line_weight is not counted quantity x a unit weight from the input; recompute.")
        if a > 0 and not any(abs(t * a - float(ln["line_value"])) <= 0.0051 for t in toks):
            fixes.append("FIX: " + tag + " line_value is not accepted quantity x a unit price from the input; recompute.")
        if a == 0 and abs(float(ln["line_value"])) > 0.0051:
            fixes.append("FIX: " + tag + " line_value must be 0.0 when nothing is accepted.")
        if not any(abs(t - abs(float(ln["test_reading"]))) < 1e-9 for t in toks):
            fixes.append("FIX: " + tag + " test_reading is not a number found in the input; copy it as written.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Print the JSON object."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(obj)
    if fixes:
        return fixes
    fixes += _consistency(obj)
    fixes += _against_input(case_input, obj)
    return fixes


def _cmp(exp: Any, got: Any, key: str, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: " + path + " has the wrong keys or type.")
            return
        for k, v in exp.items():
            _cmp(v, got[k], k, path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: " + path + " has the wrong number of entries.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, key, path + "[" + str(i) + "]", errs)
    elif key in INT_KEYS:
        if not _int_ok(got) or int(got) != int(exp):
            errs.append("FAIL: " + path + " is wrong.")
    elif key in NUM_KEYS:
        if not _is_num(got) or abs(float(got) - float(exp)) > 1e-6:
            errs.append("FAIL: " + path + " is wrong.")
    else:
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: " + path + " is wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    _cmp(exp, obj, "", "answer", errors)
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
