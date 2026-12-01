import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse_json(text):
    text = text.strip()
    if not text:
        fail("empty reply; output a JSON object with expenditure, amount, budget_remaining, authorized.")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    s = text.find("{")
    e = text.rfind("}")
    if s != -1 and e > s:
        try:
            return json.loads(text[s:e + 1])
        except Exception:
            pass
    fail("reply is not valid JSON; output one JSON object with expenditure, amount, budget_remaining, authorized.")


def num(v, name):
    if isinstance(v, bool):
        fail(name + " must be a number.")
    if isinstance(v, (int, float)):
        try:
            d = Decimal(str(v))
        except InvalidOperation:
            fail(name + " must be a number.")
        if not d.is_finite():
            fail(name + " must be a finite number.")
        return d
    if isinstance(v, str):
        t = v.replace("$", "").replace(",", "").strip()
        try:
            d = Decimal(t)
        except InvalidOperation:
            m = re.search(r"-?\d+(?:\.\d+)?", t)
            if not m:
                fail(name + " must be a plain number like 2274 (no text).")
            d = Decimal(m.group(0))
        if not d.is_finite():
            fail(name + " must be a finite number.")
        return d
    fail(name + " must be a number.")


def auth(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        t = v.strip().lower()
        if t in ("yes", "y", "true", "authorized", "approved"):
            return True
        if t in ("no", "n", "false", "unauthorized", "not authorized", "not approved", "unapproved"):
            return False
    fail('authorized must be "yes" or "no".')


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        try:
            with open(args.input, encoding="utf-8") as f:
                raw = f.read()
        except Exception:
            fail("could not read the reply.")
        d = parse_json(raw)
        if not isinstance(d, dict):
            fail("reply must be a JSON object.")
        for k in ("expenditure", "amount", "budget_remaining", "authorized"):
            if k not in d:
                fail("missing key " + k + "; reply needs expenditure, amount, budget_remaining, authorized.")
        name = d["expenditure"]
        if not isinstance(name, str) or not name.strip():
            fail("expenditure must be a non-empty string.")
        amount = num(d["amount"], "amount")
        budget = num(d["budget_remaining"], "budget_remaining")
        ok = auth(d["authorized"])
        rem = budget - amount
        if not ok:
            cat = "unauthorized"
        elif amount <= budget:
            cat = "authorized_within_budget"
        else:
            cat = "authorized_over_budget"
        out = {
            "category": cat,
            "expenditure": name.strip().lower().rstrip(".,;: "),
            "amount": float(amount) + 0.0,
            "remaining_budget": round(float(rem), 2) + 0.0,
        }
        print(json.dumps(out))
        sys.exit(0)
    except SystemExit:
        raise
    except BaseException as ex:
        print("FIX: unexpected problem (" + type(ex).__name__ + "); output a JSON object with expenditure, amount, budget_remaining, authorized.")
        sys.exit(1)


main()
