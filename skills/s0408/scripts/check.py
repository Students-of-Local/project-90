#!/usr/bin/env python3
from __future__ import annotations

import json
import sys


def check_runtime(case_input, output):
    fixes = []
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict) or set(obj.keys()) != {"assignments"}:
        fixes.append("FIX: Top-level object must have only the key 'assignments'.")
    elif not isinstance(obj["assignments"], list):
        fixes.append("FIX: 'assignments' must be an array.")
    return fixes


def check_grade(case, output):
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if type(got) is not dict or set(got) != set(exp):
        return ["FAIL: wrong top-level keys"]
    ga, ea = got["assignments"], exp["assignments"]
    if type(ga) is not list or len(ga) != len(ea):
        return ["FAIL: assignments mismatch"]
    for g, e in zip(ga, ea):
        for k in ("worker", "machine"):
            if type(g.get(k)) is not str or g.get(k) != e[k]:
                return [f"FAIL: {k} mismatch"]
        if type(g.get("hours")) not in (int, float) or abs(g["hours"] - e["hours"]) > 1e-6:
            return ["FAIL: hours mismatch"]
    return []


if __name__ == "__main__":
    sys.exit(0)
