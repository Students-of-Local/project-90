from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

DEPTS = ("merchandise_fulfillment", "materials_fulfillment")


class Fix(Exception):
    pass


def _clean(t):
    # remove thousands separators in bare numbers and $ before bare numbers
    t = re.sub(r"(?<=:)\s*\$\s*(?=\d)", " ", t)
    prev = None
    while prev != t:
        prev = t
        t = re.sub(r"(?<![\d.\"])(\d{1,3}),(\d{3})(?=[\s,}\]]|\.\d|$)", r"\1\2", t)
    return t


def _loads(t):
    try:
        return json.loads(t)
    except Exception:
        pass
    c = _clean(t)
    return json.loads(c)


def parse_json(text):
    t = text.strip()
    if not t:
        raise Fix("the reply is empty; answer with one JSON object with keys customer, order_ref, department, lines")
    try:
        return _loads(t)
    except Exception:
        pass
    a = t.find("{")
    b = t.rfind("}")
    if a < 0 or b <= a:
        raise Fix("the reply is not a JSON object; answer with one JSON object only")
    try:
        return _loads(t[a:b + 1])
    except Exception:
        raise Fix("the reply is not valid JSON (no commas inside numbers, no $ signs); answer with one valid JSON object only")


def to_dec(v, name):
    if isinstance(v, bool):
        raise Fix(name + " must be a number")
    if isinstance(v, (int, float)):
        try:
            return Decimal(repr(v))
        except InvalidOperation:
            raise Fix(name + " must be a number")
    if isinstance(v, str):
        s = v.strip().replace("$", "").replace(",", "")
        try:
            return Decimal(s)
        except InvalidOperation:
            raise Fix(name + " must be a number without text")
    raise Fix(name + " must be a number")


def build(data):
    if not isinstance(data, dict):
        raise Fix("the reply must be a JSON object with keys customer, order_ref, department, lines")
    for k in ("customer", "order_ref", "department", "lines"):
        if k not in data:
            raise Fix("missing key '" + k + "'; include customer, order_ref, department and lines")
    for k in ("customer", "order_ref"):
        if not isinstance(data[k], str) or not data[k].strip():
            raise Fix(k + " must be a non-empty string copied from the order")
    dept = data["department"]
    if dept not in DEPTS:
        raise Fix("department must be exactly merchandise_fulfillment or materials_fulfillment (finished goods/merchandise/retail -> merchandise_fulfillment; materials/raw stock/supplies -> materials_fulfillment)")
    lines = data["lines"]
    if not isinstance(lines, list) or not lines:
        raise Fix("lines must be a non-empty list of {\"quantity\": int, \"unit_price\": number}")
    total = Decimal(0)
    for i, ln in enumerate(lines):
        if not isinstance(ln, dict):
            raise Fix("lines[" + str(i) + "] must be an object with quantity and unit_price")
        if "quantity" not in ln or "unit_price" not in ln:
            raise Fix("lines[" + str(i) + "] needs both quantity and unit_price")
        q = to_dec(ln["quantity"], "quantity")
        p = to_dec(ln["unit_price"], "unit_price")
        total += q * p
    total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "customer": data["customer"].strip(),
        "order_ref": data["order_ref"].strip(),
        "department": dept,
        "line_count": len(lines),
        "total": float(total),
    }


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    try:
        args = ap.parse_args()
    except SystemExit:
        raise Fix("call with --input <file>")
    try:
        text = Path(args.input).read_text(encoding="utf-8")
    except Exception:
        raise Fix("could not read the reply file")
    return build(parse_json(text))


def main():
    try:
        out = run()
        sys.stdout.write(json.dumps(out) + "\n")
        return 0
    except Fix as e:
        print("FIX: " + str(e))
        return 1
    except BaseException:
        print("FIX: the reply could not be processed; answer with one JSON object with keys customer, order_ref, department, lines")
        return 1


if __name__ == "__main__":
    sys.exit(main())
