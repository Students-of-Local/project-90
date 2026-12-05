#!/usr/bin/env python3
"""Two-layer checker for s0958 (daily retail log -> purchase/sale/requisition record).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime plus comparison with case["expected"].
FIX lines name the rule that failed, never the expected value.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KINDS = ("purchase", "sale", "requisition")
CUES = {
    "purchase": ["purchase received from", "vendor delivery from"],
    "sale": ["sale at register to", "sold to"],
    "requisition": ["requisition issued to", "stock requisition for"],
}
TOP = ("store", "entries", "purchases_total", "sales_total", "requisitions_total", "net_units")
ENTRY = ("doc_no", "kind", "amount")
TOTAL_KEY = {"purchase": "purchases_total", "sale": "sales_total", "requisition": "requisitions_total"}
TOL = 0.001


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    return _is_num(v) and float(v) == int(v)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty. Reply with the JSON record only."
    if s.startswith("```"):
        lines = s.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        obj = json.loads(s)
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object and no other text."
    return obj, None


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be one JSON object."]
    missing = [k for k in TOP if k not in obj]
    extra = [k for k in obj if k not in TOP]
    if missing:
        fixes.append("FIX: Missing top-level keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove keys that are not in the skeleton: " + ", ".join(map(str, extra)) + ".")
    if fixes:
        return fixes
    if not isinstance(obj["store"], str) or not obj["store"]:
        fixes.append("FIX: store must be a non-empty string.")
    for k in ("purchases_total", "sales_total", "requisitions_total"):
        if not _is_num(obj[k]):
            fixes.append("FIX: %s must be a JSON number (not a string)." % k)
        elif obj[k] < 0:
            fixes.append("FIX: %s cannot be negative." % k)
    if not _is_int(obj["net_units"]):
        fixes.append("FIX: net_units must be a whole JSON number (not a string).")
    ents = obj["entries"]
    if not isinstance(ents, list) or not ents:
        fixes.append("FIX: entries must be a non-empty list with one record per document line.")
        return fixes
    for i, e in enumerate(ents, 1):
        if not isinstance(e, dict):
            fixes.append("FIX: entry %d must be an object." % i)
            continue
        if set(e.keys()) != set(ENTRY):
            fixes.append("FIX: entry %d must have exactly the keys doc_no, kind, amount." % i)
            continue
        if not isinstance(e["doc_no"], str) or not e["doc_no"]:
            fixes.append("FIX: entry %d doc_no must be a non-empty string." % i)
        if e["kind"] not in KINDS:
            fixes.append("FIX: entry %d kind must be exactly purchase, sale or requisition." % i)
        if not _is_num(e["amount"]):
            fixes.append("FIX: entry %d amount must be a JSON number (not a string)." % i)
        elif e["amount"] < 0:
            fixes.append("FIX: entry %d amount cannot be negative." % i)
    return fixes


def _line_for(text: str, doc: str) -> str:
    for line in text.splitlines():
        if doc in line:
            return line
    return ""


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(obj)
    if fixes:
        return fixes
    text = _text(case_input)
    if obj["store"] not in text:
        fixes.append("FIX: store must be copied character for character from the log header.")
    sums = {k: 0.0 for k in KINDS}
    for i, e in enumerate(obj["entries"], 1):
        doc = e["doc_no"]
        if doc not in text:
            fixes.append("FIX: entry %d doc_no does not appear in the log; copy it character for character." % i)
            continue
        low = _line_for(text, doc).lower()
        matched = [k for k, cs in CUES.items() if any(c in low for c in cs)]
        if len(matched) == 1 and e["kind"] != matched[0]:
            fixes.append("FIX: entry %d (%s) kind must follow the cue words on its own line, not the document prefix." % (i, doc))
        if e["kind"] in sums:
            sums[e["kind"]] += float(e["amount"])
    for k in KINDS:
        if abs(sums[k] - float(obj[TOTAL_KEY[k]])) > 0.0051:
            fixes.append("FIX: %s must equal the sum of the amounts of the %s entries; add them again." % (TOTAL_KEY[k], k))
    return fixes


def _expected(case: dict[str, Any]) -> Any:
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    return exp


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err or _structure(obj):
        return errors or ["FAIL: output does not have the required structure."]
    exp = _expected(case)
    if not isinstance(exp, dict):
        return errors + ["FAIL: case has no usable expected answer."]
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: top-level keys differ from the answer key.")
        return errors
    if obj["store"] != exp["store"]:
        errors.append("FAIL: store differs from the answer key.")
    ents, eents = obj["entries"], exp["entries"]
    if len(ents) != len(eents):
        errors.append("FAIL: number of entries differs from the answer key.")
    else:
        for i, (a, b) in enumerate(zip(ents, eents), 1):
            if a["doc_no"] != b["doc_no"]:
                errors.append("FAIL: entry %d doc_no differs from the answer key." % i)
            if a["kind"] != b["kind"]:
                errors.append("FAIL: entry %d kind differs from the answer key." % i)
            if abs(float(a["amount"]) - float(b["amount"])) > TOL:
                errors.append("FAIL: entry %d amount differs from the answer key." % i)
    for k in ("purchases_total", "sales_total", "requisitions_total"):
        if abs(float(obj[k]) - float(exp[k])) > TOL:
            errors.append("FAIL: %s differs from the answer key." % k)
    if int(obj["net_units"]) != int(exp["net_units"]):
        errors.append("FAIL: net_units differs from the answer key.")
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
