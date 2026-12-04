#!/usr/bin/env python3
"""Two-layer checker for s0162 (import documentation request/compile).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime + exact comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CANON = [
    "commercial_invoice",
    "packing_list",
    "bill_of_lading",
    "air_waybill",
    "truck_manifest",
    "certificate_of_origin",
    "health_certificate",
    "mill_certificate",
]
CARRIER_DOCS = {"bill_of_lading", "air_waybill", "truck_manifest"}
KEYS = [
    "shipment_ref", "importer", "exporter", "carrier", "required_documents", "file_review",
    "compiled_documents", "requests", "compiled_count", "request_count", "ready_to_file",
]
DISPOSITIONS = {"compile", "replace", "set_aside"}
REASONS = {"missing", "defective"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _canon_sorted(lst: list) -> bool:
    if not all(isinstance(x, str) and x in CANON for x in lst):
        return False
    idx = [CANON.index(x) for x in lst]
    return all(a < b for a, b in zip(idx, idx[1:]))


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output must be one JSON object only: no code fences, no comments, no extra text."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    miss = [k for k in KEYS if k not in data]
    extra = [k for k in data if k not in KEYS]
    if miss:
        fixes.append("FIX: Missing keys: " + ", ".join(miss))
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra))
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)

    for k in ("shipment_ref", "importer", "exporter", "carrier"):
        v = data[k]
        if not isinstance(v, str):
            fixes.append(f"FIX: {k} must be a string copied from the input.")
        elif v not in text:
            fixes.append(f"FIX: {k} '{v}' does not appear in the input; copy it character for character.")

    req = data["required_documents"]
    if not isinstance(req, list) or not _canon_sorted(req):
        fixes.append("FIX: required_documents must be a list of document names in the fixed order commercial_invoice, packing_list, bill_of_lading, air_waybill, truck_manifest, certificate_of_origin, health_certificate, mill_certificate, with no repeats.")
        req = None

    fr = data["file_review"]
    comp_n = 0
    repl_n = 0
    if not isinstance(fr, list):
        fixes.append("FIX: file_review must be a list.")
    else:
        for i, item in enumerate(fr):
            if not isinstance(item, dict) or set(item) != {"reference", "disposition"}:
                fixes.append(f"FIX: file_review item {i + 1} must have exactly reference and disposition.")
                continue
            ref, disp = item["reference"], item["disposition"]
            if not isinstance(ref, str) or ref not in text:
                fixes.append(f"FIX: file_review item {i + 1} reference must be copied exactly from the document log.")
            if not isinstance(disp, str) or disp not in DISPOSITIONS:
                fixes.append(f"FIX: file_review item {i + 1} disposition must be compile, replace or set_aside.")
            elif disp == "compile":
                comp_n += 1
            elif disp == "replace":
                repl_n += 1

    cd = data["compiled_documents"]
    if not isinstance(cd, list) or not _canon_sorted(cd):
        fixes.append("FIX: compiled_documents must be document names in the fixed order, no repeats.")
        cd = None

    rq = data["requests"]
    rq_docs = []
    defective_n = 0
    if not isinstance(rq, list):
        fixes.append("FIX: requests must be a list.")
        rq = None
    else:
        for i, item in enumerate(rq):
            if not isinstance(item, dict) or set(item) != {"document", "send_to", "reason"}:
                fixes.append(f"FIX: requests item {i + 1} must have exactly document, send_to and reason.")
                rq = None
                break
            doc, to, why = item["document"], item["send_to"], item["reason"]
            if not isinstance(doc, str) or doc not in CANON:
                fixes.append(f"FIX: requests item {i + 1} has an unknown document name.")
                continue
            rq_docs.append(doc)
            want = "carrier" if doc in CARRIER_DOCS else "exporter"
            if to != want:
                fixes.append(f"FIX: {doc} must be requested from the {want}.")
            if not isinstance(why, str) or why not in REASONS:
                fixes.append(f"FIX: requests item {i + 1} reason must be missing or defective.")
            elif why == "defective":
                defective_n += 1
        if rq is not None and not _canon_sorted(rq_docs):
            fixes.append("FIX: requests must follow the fixed document order with no repeats.")

    cc, rc, ready = data["compiled_count"], data["request_count"], data["ready_to_file"]
    if not _is_int(cc):
        fixes.append("FIX: compiled_count must be an integer.")
    if not _is_int(rc):
        fixes.append("FIX: request_count must be an integer.")
    if not isinstance(ready, bool):
        fixes.append("FIX: ready_to_file must be true or false (no quotes).")
    if fixes:
        return fixes

    if cc != len(cd):
        fixes.append("FIX: compiled_count must equal the number of items in compiled_documents.")
    if rc != len(rq):
        fixes.append("FIX: request_count must equal the number of items in requests.")
    if ready != (len(rq) == 0):
        fixes.append("FIX: ready_to_file is true only when requests is empty.")
    if comp_n != len(cd):
        fixes.append("FIX: the number of 'compile' lines in file_review must equal compiled_documents length.")
    if repl_n != defective_n:
        fixes.append("FIX: the number of 'replace' lines in file_review must equal the requests with reason defective.")
    if req is not None:
        if set(cd) & set(rq_docs):
            fixes.append("FIX: a document cannot be both compiled and requested.")
        if set(cd) | set(rq_docs) != set(req) or len(cd) + len(rq_docs) != len(req):
            fixes.append("FIX: every required document must appear exactly once, either in compiled_documents or in requests.")
    return fixes


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}")
    elif isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            errs.append(f"FAIL: {path} must be a number")
        elif isinstance(exp, int) or float(exp) == int(exp):
            if not _is_int(got) or int(got) != int(exp):
                errs.append(f"FAIL: {path} expected {exp!r}")
        elif abs(float(got) - float(exp)) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp!r}")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} expected a list of {len(exp)} items")
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _eq(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append(f"FAIL: {path} must have exactly the keys {sorted(exp)}")
        else:
            for k in exp:
                _eq(exp[k], got[k], f"{path}.{k}", errs)
    elif exp is None:
        if got is not None:
            errs.append(f"FAIL: {path} expected null")
    else:
        errs.append(f"FAIL: {path} unsupported expected type")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is not valid JSON."]
    got = json.loads(output)
    _eq(expected, got, "answer", errors)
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
