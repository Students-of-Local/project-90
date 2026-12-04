#!/usr/bin/env python3
"""Two-layer checker for s0162 (import document request/compile checklist).

Layer 1 (runtime): sees only the input and the answer; shape and self-consistency.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ACTIONS = ["not_required", "on_file", "compile", "request"]
PARTIES = ["none", "seller", "exporter", "carrier", "importer"]
PARTY = {
    "commercial_invoice": "seller",
    "packing_list": "seller",
    "certificate_of_origin": "exporter",
    "bill_of_lading": "carrier",
    "air_waybill": "carrier",
    "truck_manifest": "carrier",
    "power_of_attorney": "importer",
    "importer_security_filing": "importer",
}
TOP_KEYS = ["shipment_ref", "importer", "documents", "open_items"]
DOC_KEYS = ["doc_type", "action", "request_from"]


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if text.startswith("```"):
        text = re.sub(r"^```[A-Za-z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text), None
    except ValueError:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _runtime(case_input: Any, output: str):
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err], None
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."], None
    if sorted(obj.keys()) != sorted(TOP_KEYS):
        fixes.append("FIX: Top-level keys must be exactly shipment_ref, importer, documents, open_items.")
        return fixes, obj
    text = _input_text(case_input)
    for key in ("shipment_ref", "importer"):
        v = obj[key]
        if not isinstance(v, str):
            fixes.append(f"FIX: {key} must be a string.")
        elif v not in text:
            fixes.append(f"FIX: {key} must be copied exactly from the input; '{v}' is not in the input.")
    docs = obj["documents"]
    if not isinstance(docs, list) or not docs:
        fixes.append("FIX: documents must be a non-empty list with one entry per log line.")
        return fixes, obj
    count = 0
    for i, d in enumerate(docs):
        where = f"documents[{i}]"
        if not isinstance(d, dict) or sorted(d.keys()) != sorted(DOC_KEYS):
            fixes.append(f"FIX: {where} must have exactly doc_type, action, request_from.")
            continue
        t, a, p = d["doc_type"], d["action"], d["request_from"]
        if not isinstance(t, str) or t not in PARTY:
            fixes.append(f"FIX: {where}.doc_type must be one of the 8 snake_case document types.")
            continue
        if not isinstance(a, str) or a not in ACTIONS:
            fixes.append(f"FIX: {where}.action must be one of not_required, on_file, compile, request.")
            continue
        if not isinstance(p, str) or p not in PARTIES:
            fixes.append(f"FIX: {where}.request_from must be one of none, seller, exporter, carrier, importer.")
            continue
        want = PARTY[t] if a == "request" else "none"
        if p != want:
            fixes.append(f"FIX: {where}.request_from must be '{want}' when doc_type is {t} and action is {a}.")
        if a in ("compile", "request"):
            count += 1
    oi = obj["open_items"]
    if not _is_int(oi):
        fixes.append("FIX: open_items must be an integer.")
    elif int(oi) != count:
        fixes.append(f"FIX: open_items must equal the number of compile and request entries ({count}).")
    return fixes, obj


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes, _ = _runtime(case_input, output)
    return fixes


def _same(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if isinstance(b, bool):
        ok = a is b
    elif isinstance(b, int):
        ok = _is_int(a) and int(a) == b
    elif isinstance(b, float):
        ok = isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) < 1e-9
    elif isinstance(b, str):
        ok = isinstance(a, str) and a == b
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            ok = False
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                _same(x, y, f"{path}[{i}]", errs)
            return
    elif isinstance(b, dict):
        if not isinstance(a, dict) or sorted(a.keys()) != sorted(b.keys()):
            ok = False
        else:
            for k in b:
                _same(a[k], b[k], f"{path}.{k}", errs)
            return
    else:
        ok = a == b
    if not ok:
        errs.append(f"FAIL: {path} differs from the expected value.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes, obj = _runtime(case["input"], output)
    errors = list(fixes)
    if obj is None:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _same(obj, expected, "answer", errors)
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
