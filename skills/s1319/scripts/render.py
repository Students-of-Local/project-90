from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
STATUSES = ("billable", "warranty", "disputed")


class Bad(Exception):
    pass


def num(v, name):
    if isinstance(v, bool):
        raise Bad("%s must be a number" % name)
    if isinstance(v, str):
        s = v.replace("$", "").replace("%", "").strip()
        try:
            d = Decimal(s)
        except Exception:
            raise Bad("%s must be a plain number, got %r" % (name, v))
    elif isinstance(v, int):
        d = Decimal(v)
    elif isinstance(v, float):
        if not math.isfinite(v):
            raise Bad("%s must be finite" % name)
        d = Decimal(str(v))
    else:
        raise Bad("%s must be a number" % name)
    if not d.is_finite():
        raise Bad("%s must be finite" % name)
    if d < 0:
        raise Bad("%s must not be negative" % name)
    return d


def rnd(d):
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def parse(text):
    t = text.strip()
    if not t:
        raise Bad("the reply is empty; output one JSON object")
    a = t.find("{")
    b = t.rfind("}")
    if a < 0 or b <= a:
        raise Bad("the reply is not a JSON object")
    try:
        obj = json.loads(t[a:b + 1])
    except Exception:
        raise Bad("the reply is not valid JSON")
    if not isinstance(obj, dict):
        raise Bad("the reply must be a JSON object")
    return obj


def compute(obj):
    need = ["record_id", "customer", "status", "labor_rate", "labor_minutes",
            "parts", "expenses", "tax_rate_percent"]
    missing = [k for k in need if k not in obj]
    if missing:
        raise Bad("missing keys: " + ", ".join(missing))
    rid = obj["record_id"]
    cust = obj["customer"]
    if not isinstance(rid, str) or not rid.strip():
        raise Bad("record_id must be the order number string")
    if not isinstance(cust, str) or not cust.strip():
        raise Bad("customer must be the customer name string")
    status = obj["status"]
    if status not in STATUSES:
        raise Bad("status must be one of billable, warranty, disputed")
    rate = num(obj["labor_rate"], "labor_rate")
    minutes = num(obj["labor_minutes"], "labor_minutes")
    tax_rate = num(obj["tax_rate_percent"], "tax_rate_percent")
    parts = obj["parts"]
    if not isinstance(parts, list):
        raise Bad("parts must be a list of {unit_price, quantity}")
    exps = obj["expenses"]
    if not isinstance(exps, list):
        raise Bad("expenses must be a list of numbers ([] when none)")

    parts_sum = Decimal(0)
    for i, p in enumerate(parts):
        if not isinstance(p, dict) or "unit_price" not in p or "quantity" not in p:
            raise Bad("parts[%d] must have unit_price and quantity" % i)
        parts_sum += num(p["unit_price"], "unit_price") * num(p["quantity"], "quantity")
    exp_sum = Decimal(0)
    for i, e in enumerate(exps):
        exp_sum += num(e, "expenses[%d]" % i)

    hours = minutes / Decimal(60)
    labor_total = rnd(hours * rate)
    parts_total = rnd(parts_sum)
    expense_total = rnd(exp_sum)
    # tax: float arithmetic with Python round(), as the reference bill does
    taxable = float(labor_total + parts_total)
    tax_f = round(taxable * float(tax_rate) / 100.0, 2)
    tax_total = Decimal(str(tax_f))
    grand = labor_total + parts_total + expense_total + tax_total
    return {
        "record_id": rid,
        "customer": cust,
        "labor_hours": float(rnd(hours)),
        "labor_total": float(labor_total),
        "parts_total": float(parts_total),
        "expense_total": float(expense_total),
        "tax_total": float(tax_total),
        "grand_total": float(rnd(grand)),
        "status": status,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, "r", encoding="utf-8") as f:
            text = f.read()
        out = compute(parse(text))
        print(json.dumps(out))
        return 0
    except Bad as e:
        print("FIX: %s. Reply with one JSON object with keys record_id, customer, status, labor_rate, labor_minutes, parts, expenses, tax_rate_percent." % e)
        return 1
    except SystemExit:
        print("FIX: could not read the reply file.")
        return 1
    except Exception as e:
        print("FIX: could not process the reply (%s). Output one valid JSON object." % type(e).__name__)
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one valid JSON object.")
        code = 1
    sys.exit(0 if code == 0 else 1)
