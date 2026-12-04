#!/usr/bin/env python3
"""Two-layer checker for s0140 (order review -> demand and quantity to buy)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ORDER_KEYS = ["order_no", "product", "quantity", "decision"]
PRODUCT_KEYS = ["product", "on_hand", "demand", "to_buy", "action"]


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "Output is empty."
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s), None
    except Exception as exc:  # noqa: BLE001
        return None, "Output is not valid JSON (%s). Reply with one JSON object only." % exc


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _structure(data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object with keys orders and products."]
    if sorted(data.keys()) != ["orders", "products"]:
        return ["FIX: Top-level keys must be exactly orders and products."]
    for key, keys in (("orders", ORDER_KEYS), ("products", PRODUCT_KEYS)):
        arr = data[key]
        if not isinstance(arr, list):
            fixes.append("FIX: %s must be a list." % key)
            continue
        for i, item in enumerate(arr):
            where = "%s[%d]" % (key, i)
            if not isinstance(item, dict):
                fixes.append("FIX: %s must be an object." % where)
                continue
            if sorted(item.keys()) != sorted(keys):
                fixes.append("FIX: %s must have exactly the keys %s." % (where, ", ".join(keys)))
                continue
            for k in keys:
                v = item[k]
                if k in ("order_no", "product", "decision", "action"):
                    if not isinstance(v, str):
                        fixes.append("FIX: %s.%s must be a string." % (where, k))
                else:
                    if not _is_int(v):
                        fixes.append("FIX: %s.%s must be a whole number written as digits only (no commas, no quotes)." % (where, k))
                    elif v < 0:
                        fixes.append("FIX: %s.%s must not be negative." % (where, k))
            if key == "orders" and isinstance(item.get("decision"), str) and item["decision"] not in ("count", "skip"):
                fixes.append("FIX: %s.decision must be count or skip." % where)
            if key == "products" and isinstance(item.get("action"), str) and item["action"] not in ("buy", "covered", "no_demand"):
                fixes.append("FIX: %s.action must be buy, covered or no_demand." % where)
    return fixes


def _consistency(data: dict) -> list[str]:
    fixes: list[str] = []
    names = [p["product"] for p in data["products"]]
    demand: dict[str, int] = {}
    for i, o in enumerate(data["orders"]):
        if o["product"] not in names:
            fixes.append("FIX: orders[%d].product '%s' is not a product name in the stock sheet; copy it exactly." % (i, o["product"]))
        if o["decision"] == "count":
            demand[o["product"]] = demand.get(o["product"], 0) + int(o["quantity"])
    for i, p in enumerate(data["products"]):
        d = demand.get(p["product"], 0)
        if int(p["demand"]) != d:
            fixes.append("FIX: products[%d] (%s) demand must be the sum of quantities of its 'count' orders = %d." % (i, p["product"], d))
        have = int(p["on_hand"])
        pd = int(p["demand"])
        want_buy = pd - have if pd > have else 0
        if int(p["to_buy"]) != want_buy:
            fixes.append("FIX: products[%d] (%s) to_buy must be demand minus on_hand when positive, else 0 (= %d for your demand %d)." % (i, p["product"], want_buy, pd))
        want_act = "no_demand" if pd == 0 else ("buy" if pd > have else "covered")
        if p["action"] != want_act:
            fixes.append("FIX: products[%d] (%s) action must be %s." % (i, p["product"], want_act))
    return fixes


def _text_checks(case_input: Any, data: dict) -> list[str]:
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    nums = text.replace(",", "")

    def has_num(n: int) -> bool:
        return re.search(r"(?<![0-9])%d(?![0-9])" % n, nums) is not None

    for i, o in enumerate(data["orders"]):
        if o["order_no"] not in text:
            fixes.append("FIX: orders[%d].order_no '%s' is not in the input; copy it exactly." % (i, o["order_no"]))
        if o["product"] not in text:
            fixes.append("FIX: orders[%d].product '%s' is not in the input; copy it exactly." % (i, o["product"]))
        q = int(o["quantity"])
        if q != 0 and not has_num(q):
            fixes.append("FIX: orders[%d].quantity %d does not appear in the input; copy the order quantity without commas." % (i, q))
    for i, p in enumerate(data["products"]):
        if p["product"] not in text:
            fixes.append("FIX: products[%d].product '%s' is not in the input; copy it exactly." % (i, p["product"]))
        h = int(p["on_hand"])
        if h != 0 and not has_num(h):
            fixes.append("FIX: products[%d].on_hand %d does not appear in the input; copy the on-hand quantity without commas." % (i, h))
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return ["FIX: " + err]
    fixes = _structure(data)
    if fixes:
        return fixes
    fixes = _consistency(data)
    fixes += _text_checks(case_input, data)
    return fixes


def _diff(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool) or isinstance(got, bool):
        if exp is not got:
            out.append("FAIL: %s differs." % path)
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict) or sorted(exp.keys()) != sorted(got.keys()):
            out.append("FAIL: %s has wrong keys or type." % path)
            return
        for k in exp:
            _diff(exp[k], got[k], path + "." + k, out)
        return
    if isinstance(exp, list):
        if not isinstance(got, list) or len(exp) != len(got):
            out.append("FAIL: %s has wrong length or type." % path)
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _diff(a, b, "%s[%d]" % (path, i), out)
        return
    if isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append("FAIL: %s expected %r, got %r." % (path, exp, got))
        return
    if isinstance(exp, float):
        if isinstance(got, str) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: %s expected %r, got %r." % (path, exp, got))
        return
    if not isinstance(got, str) or got != exp:
        out.append("FAIL: %s expected %r, got %r." % (path, exp, got))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return ["FAIL: " + err]
    errors = _structure(data)
    if errors:
        return errors
    errors = _consistency(data)
    _diff(case["expected"], data, "answer", errors)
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
