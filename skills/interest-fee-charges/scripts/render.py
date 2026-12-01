from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

CENT = Decimal("0.01")


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def dec(value, name):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{name} must be a number string like \"12.34\"")
    s = str(value).strip().replace("$", "").replace(",", "")
    if s.endswith("%"):
        s = s[:-1]
    try:
        d = Decimal(s)
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name} must be a number string like \"12.34\", got {value!r}")
    if not d.is_finite():
        raise ValueError(f"{name} must be a finite number")
    return d


def money(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_reply(text):
    text = text.strip()
    if not text:
        fail("reply is empty; output one JSON object with principal, fees, service_charge, discount, equity and interest info.")
    obj = None
    try:
        obj = json.loads(text)
    except Exception:
        a, b = text.find("{"), text.rfind("}")
        if a != -1 and b > a:
            try:
                obj = json.loads(text[a:b + 1])
            except Exception:
                obj = None
    if not isinstance(obj, dict):
        fail("reply is not a valid JSON object; output only one JSON object.")
    return obj


def compute(obj):
    for k in ("principal", "fees", "service_charge", "discount", "equity"):
        if k not in obj:
            fail(f"missing key \"{k}\"; copy it from the input.")
    principal = dec(obj["principal"], "principal")
    fees_raw = obj["fees"]
    if isinstance(fees_raw, list):
        fees = sum((dec(f, "fees") for f in fees_raw), Decimal(0))
    else:
        fees = dec(fees_raw, "fees")
    service = dec(obj["service_charge"], "service_charge")
    discount = abs(dec(obj["discount"], "discount"))
    equity = abs(dec(obj["equity"], "equity"))
    if obj.get("interest_charge") not in (None, ""):
        interest = money(dec(obj["interest_charge"], "interest_charge"))
    elif obj.get("annual_rate_percent") not in (None, "") and obj.get("months_outstanding") not in (None, ""):
        rate = dec(obj["annual_rate_percent"], "annual_rate_percent")
        months = dec(obj["months_outstanding"], "months_outstanding")
        interest = money(principal * rate / Decimal(100) * months / Decimal(12))
    else:
        fail("give either \"interest_charge\" (if the input states interest) or both \"annual_rate_percent\" and \"months_outstanding\".")
    principal_m = money(principal)
    fees_m = money(fees)
    service_m = money(service)
    discount_m = money(discount)
    equity_m = money(equity)
    balance = money(principal_m + interest + fees_m + service_m - discount_m - equity_m)
    return {
        "interest_charge": f"{interest:.2f}",
        "fees": f"{fees_m:.2f}",
        "service_charge": f"{service_m:.2f}",
        "discount": f"{discount_m:.2f}",
        "principal": f"{principal_m:.2f}",
        "equity": f"{equity_m:.2f}",
        "balance_due": f"{balance:.2f}",
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
        obj = parse_reply(text)
        out = compute(obj)
        print(json.dumps(out))
        sys.exit(0)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        sys.exit(0 if code == 0 else 1)
    except ValueError as e:
        print("FIX: " + str(e))
        sys.exit(1)
    except BaseException as e:
        print("FIX: could not process reply (" + type(e).__name__ + "); output one valid JSON object as described.")
        sys.exit(1)


if __name__ == "__main__":
    main()
