from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


def fail(msg):
    print("FIX: " + msg)
    return 1


def load(text):
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def one(x, name):
    if isinstance(x, dict) and "amount" in x:
        x = x["amount"]
    if isinstance(x, bool):
        raise ValueError(name + " must contain only plain numbers (no $, no quotes)")
    if isinstance(x, str):
        s = x.strip().replace("$", "").replace(",", "").replace(" ", "")
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise ValueError(name + " must contain only plain numbers (no $, no quotes)")
    elif isinstance(x, (int, float)):
        d = Decimal(str(x))
    else:
        raise ValueError(name + " must contain only plain numbers (no $, no quotes)")
    if not d.is_finite():
        raise ValueError(name + " must contain only finite numbers")
    return d


def to_amounts(value, name):
    if not isinstance(value, list):
        raise ValueError(name + " must be a JSON list of numbers")
    return [one(x, name) for x in value]


def num(d):
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d == d.to_integral_value():
        return int(d)
    return float(d)


def run(path):
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
    except Exception as e:
        return fail("could not read reply: " + str(e))
    if not raw.strip():
        return fail("empty reply. Output one JSON object with property, payments, expenditures.")
    try:
        data = load(raw)
    except Exception:
        return fail("reply is not valid JSON (no commas inside numbers, no $). Output one JSON object with property, payments, expenditures.")
    if not isinstance(data, dict):
        return fail("reply must be a JSON object with property, payments, expenditures.")
    prop = data.get("property")
    if not isinstance(prop, str) or not prop.strip():
        return fail("missing key property: the property name copied exactly.")
    for k in ("payments", "expenditures"):
        if k not in data:
            return fail("missing key " + k + ": a list of plain numbers.")
    try:
        pays = to_amounts(data["payments"], "payments")
        exps = to_amounts(data["expenditures"], "expenditures")
    except ValueError as e:
        return fail(str(e))
    tc = sum(pays, Decimal(0))
    te = sum(exps, Decimal(0))
    result = {
        "property": prop.strip(),
        "total_collected": num(tc),
        "total_expenditures": num(te),
        "net_funds": num(tc - te),
    }
    print(json.dumps(result))
    return 0


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        return run(args.input)
    except SystemExit:
        return fail("call with --input <file>.")
    except Exception as e:
        return fail("unexpected error: " + str(e))


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    except BaseException:
        code = 1
    sys.exit(0 if code == 0 else 1)
