from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal

CUES = {
    "payroll": "payroll",
    "wages": "payroll",
    "supplies": "supplies",
    "food stock": "supplies",
    "equipment": "equipment",
    "utilities": "utilities",
    "miscellaneous": "other",
    "other": "other",
}


class Bad(Exception):
    pass


def parse(text):
    text = text.strip()
    if not text:
        raise Bad("reply is empty; output the JSON object")
    i = text.find("{")
    if i < 0:
        raise Bad("no JSON object found in reply")
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[i:])
    except Exception:
        raise Bad("reply is not valid JSON; put each transaction on one line and close all brackets")
    if not isinstance(obj, dict):
        raise Bad("reply must be a JSON object")
    return obj


def num(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Bad(name + " must be a number")
    return Decimal(str(v))


def out(d):
    if d == d.to_integral_value():
        return int(d)
    return float(d)


def build(obj):
    if "budget_limit" not in obj:
        raise Bad("missing budget_limit (copy the budget limit number)")
    if "transactions" not in obj:
        raise Bad("missing transactions list")
    limit = num(obj["budget_limit"], "budget_limit")
    txs = obj["transactions"]
    if not isinstance(txs, list) or not txs:
        raise Bad("transactions must be a non-empty list")
    running = Decimal(0)
    res = []
    for t in txs:
        if not isinstance(t, dict):
            raise Bad("each transaction must be an object")
        for k in ("id", "category", "amount", "authorized"):
            if k not in t:
                raise Bad("a transaction is missing " + k)
        if not isinstance(t["id"], str):
            raise Bad("id must be a string")
        cat = str(t["category"]).strip().lower()
        if cat not in CUES:
            raise Bad("category '%s' is not one of payroll, supplies, equipment, utilities, other" % cat)
        cat = CUES[cat]
        amt = num(t["amount"], "amount")
        a = t["authorized"]
        if isinstance(a, str):
            s = a.strip().lower()
            if s in ("yes", "true"):
                a = True
            elif s in ("no", "false"):
                a = False
            else:
                raise Bad("authorized must be true or false")
        if not isinstance(a, bool):
            raise Bad("authorized must be true or false")
        running += amt
        res.append({
            "id": t["id"],
            "category": cat,
            "amount": out(amt),
            "authorized": a,
            "within_budget": running <= limit,
        })
    over = running - limit
    if over < 0:
        over = Decimal(0)
    return {"transactions": res, "total_over_budget": out(over)}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        result = build(parse(text))
        print(json.dumps(result))
        return 0
    except Bad as e:
        print("FIX: " + str(e))
        return 1
    except BaseException as e:
        print("FIX: could not process reply (%s); output one JSON object with budget_limit and transactions" % type(e).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
