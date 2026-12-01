#!/usr/bin/env python3
from __future__ import annotations

import json
import math


def _is_bool(v):
    return isinstance(v, bool)


def _num_ok(a, b):
    if _is_bool(a) or _is_bool(b):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-6)


def _parse(output):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input, output):
    fixes = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(obj.get("transactions"), list):
        fixes.append("FIX: 'transactions' must be a list.")
    if not _num_ok(obj.get("total_spent"), obj.get("total_spent")) and not isinstance(obj.get("total_spent"), (int, float)):
        fixes.append("FIX: 'total_spent' must be a number.")
    for row in obj.get("transactions", []) if isinstance(obj.get("transactions"), list) else []:
        if not isinstance(row, dict):
            fixes.append("FIX: each transaction must be an object.")
            continue
        if not _is_bool(row.get("authorized")):
            fixes.append("FIX: 'authorized' must be true or false, not a string.")
        if not _is_bool(row.get("within_budget")):
            fixes.append("FIX: 'within_budget' must be true or false.")
    return fixes


def check_grade(case, output):
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = _parse(output)
    if got is None:
        return ["FAIL: not valid JSON"]
    if set(got.keys()) != set(exp.keys()):
        return ["FAIL: top-level keys differ"]
    if not _num_ok(got["total_spent"], exp["total_spent"]):
        errors.append("FAIL: total_spent differs")
    if len(got["transactions"]) != len(exp["transactions"]):
        errors.append("FAIL: transaction count differs")
        return errors
    for g, e in zip(got["transactions"], exp["transactions"]):
        if set(g.keys()) != set(e.keys()):
            errors.append("FAIL: transaction keys differ")
            continue
        if type(g["id"]) is not str or g["id"] != e["id"]:
            errors.append("FAIL: id differs")
        if type(g["category"]) is not str or g["category"] != e["category"]:
            errors.append("FAIL: category differs")
        if not _num_ok(g["amount"], e["amount"]):
            errors.append("FAIL: amount differs")
        if not _is_bool(g["authorized"]) or g["authorized"] != e["authorized"]:
            errors.append("FAIL: authorized differs")
        if not _is_bool(g["within_budget"]) or g["within_budget"] != e["within_budget"]:
            errors.append("FAIL: within_budget differs")
    return errors


if __name__ == "__main__":
    pass
