#!/usr/bin/env python3
"""Two-layer checker for s0144 (order/shipment confirmation e-mail queue).

Layer 1 (runtime): sees only the input and the candidate output; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = {"store_name", "from_address", "orders"}
ORDER_KEYS = {
    "order_id", "greeting_name", "to_address", "order_total",
    "order_confirmation", "shipment_confirmation", "tracking_number", "tracking_site",
}
ORDER_CONF = ("send", "already_sent", "hold")
SHIP_CONF = ("send", "already_sent", "wait", "hold")
SITES = ("ups.com", "fedex.com", "usps.com", "dhl.com", "none")
TOL = 0.004


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def _load(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, "FIX: Output is empty. Reply with one JSON object."
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s), None
    except ValueError as exc:
        return None, "FIX: Output is not valid JSON (%s). Reply with only one JSON object." % exc


def _validate(obj: Any, text: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with store_name, from_address, orders."]
    if set(obj) != TOP_KEYS:
        return ["FIX: Top-level keys must be exactly store_name, from_address, orders."]
    for k in ("store_name", "from_address"):
        v = obj[k]
        if not isinstance(v, str):
            fixes.append("FIX: %s must be a string." % k)
        elif v not in text:
            fixes.append("FIX: %s must be copied exactly from the input header." % k)
    orders = obj["orders"]
    if not isinstance(orders, list) or not orders:
        fixes.append("FIX: orders must be a non-empty list with one entry per order.")
        return fixes
    for i, o in enumerate(orders, 1):
        tag = "orders[%d]" % i
        if not isinstance(o, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(o) != ORDER_KEYS:
            fixes.append("FIX: %s keys must be exactly %s." % (tag, ", ".join(sorted(ORDER_KEYS))))
            continue
        for k in ("order_id", "greeting_name", "to_address", "tracking_number"):
            v = o[k]
            if not isinstance(v, str):
                fixes.append("FIX: %s.%s must be a string." % (tag, k))
            elif v not in text:
                fixes.append("FIX: %s.%s must be copied exactly from the input (got %r)." % (tag, k, v))
        if isinstance(o["to_address"], str) and "@" not in o["to_address"]:
            fixes.append("FIX: %s.to_address must be the customer e-mail address." % tag)
        t = o["order_total"]
        if not _is_num(t):
            fixes.append("FIX: %s.order_total must be a number (no quotes, no $)." % tag)
        elif t < 0:
            fixes.append("FIX: %s.order_total cannot be negative." % tag)
        for k, allowed in (("order_confirmation", ORDER_CONF),
                           ("shipment_confirmation", SHIP_CONF),
                           ("tracking_site", SITES)):
            v = o[k]
            if not isinstance(v, str) or v not in allowed:
                fixes.append("FIX: %s.%s must be one of %s." % (tag, k, ", ".join(allowed)))
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _load(output)
    if err:
        return [err]
    return _validate(obj, _text(case_input))


def _cmp(e: Any, g: Any, path: str, out: list[str]) -> None:
    if len(out) >= 8:
        return
    if isinstance(e, bool):
        if not (isinstance(g, bool) and g == e):
            out.append("FAIL: %s expected %r, got %r" % (path, e, g))
    elif isinstance(e, (int, float)):
        if not _is_num(g):
            out.append("FAIL: %s expected a number %r, got %r" % (path, e, g))
        elif abs(float(e) - float(g)) >= TOL:
            out.append("FAIL: %s expected %r, got %r" % (path, e, g))
    elif isinstance(e, str):
        if not (isinstance(g, str) and g == e):
            out.append("FAIL: %s expected %r, got %r" % (path, e, g))
    elif isinstance(e, list):
        if not isinstance(g, list) or len(g) != len(e):
            out.append("FAIL: %s expected a list of %d items" % (path, len(e)))
        else:
            for i, (a, b) in enumerate(zip(e, g)):
                _cmp(a, b, "%s[%d]" % (path, i), out)
    elif isinstance(e, dict):
        if not isinstance(g, dict) or set(g) != set(e):
            out.append("FAIL: %s keys differ from expected" % path)
        else:
            for k in e:
                _cmp(e[k], g[k], "%s.%s" % (path, k), out)
    else:
        if e != g:
            out.append("FAIL: %s expected %r, got %r" % (path, e, g))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _load(output)
    if err:
        return errors
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            pass
    if isinstance(exp, dict) and "orders" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    _cmp(exp, obj, "$", errors)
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
