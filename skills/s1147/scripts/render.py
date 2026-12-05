from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

TYPES = ("check_cash", "card_advance")
YESNO = ("yes", "no")
NUMS = ("amount_usd", "fee_rate_pct", "single_limit_usd", "daily_remaining_usd")


class Bad(Exception):
    pass


def to_num(name, v):
    if isinstance(v, bool):
        raise Bad("%s must be a number" % name)
    if isinstance(v, (int, float)):
        d = Decimal(str(v))
    elif isinstance(v, str):
        s = re.sub(r"usd|percent|[%,$\s]", "", v, flags=re.I)
        try:
            d = Decimal(s)
        except Exception:
            raise Bad("%s must be a plain number, got %r" % (name, v))
    else:
        raise Bad("%s must be a number" % name)
    if not d.is_finite() or d < 0:
        raise Bad("%s must be a non-negative number" % name)
    return d


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except Exception:
        raise Bad("could not read the reply; answer with one JSON object")
    a = text.find("{")
    b = text.rfind("}")
    if a < 0 or b <= a:
        raise Bad("reply must be one JSON object with the required keys")
    try:
        obj = json.loads(text[a:b + 1])
    except Exception:
        raise Bad("reply is not valid JSON; output one JSON object only")
    if not isinstance(obj, dict):
        raise Bad("reply must be a JSON object")
    return obj


def money(d):
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def build(obj):
    patron = obj.get("patron")
    if not isinstance(patron, str) or not patron.strip():
        raise Bad("patron missing: copy the patron name")
    patron = re.sub(r"\s*#\d+\s*$", "", patron.strip())
    ttype = obj.get("transaction_type")
    if ttype not in TYPES:
        raise Bad("transaction_type must be check_cash or card_advance")
    vals = {}
    for k in NUMS:
        if k not in obj:
            raise Bad("missing key %s" % k)
        vals[k] = to_num(k, obj[k])
    idv = obj.get("id_verified")
    if idv not in YESNO:
        raise Bad("id_verified must be yes or no")
    cb = obj.get("chargeback_flag")
    if cb not in YESNO:
        raise Bad("chargeback_flag must be yes or no")
    amt = vals["amount_usd"]
    if ttype == "card_advance":
        fee = (amt * vals["fee_rate_pct"] / Decimal(100)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        fee = Decimal(0)
    if idv == "no":
        disp, reason = "referred", "failed_id_check"
    elif cb == "yes":
        disp, reason = "referred", "chargeback_flag"
    elif amt > vals["single_limit_usd"]:
        disp, reason = "declined", "over_single_limit"
    elif amt > vals["daily_remaining_usd"]:
        disp, reason = "declined", "over_daily_limit"
    else:
        disp, reason = "approved", "within_limit"
    net = amt - fee if disp == "approved" else Decimal(0)
    return {
        "patron": patron,
        "transaction_type": ttype,
        "disposition": disp,
        "amount_usd": money(amt),
        "fee_usd": money(fee),
        "net_cash_usd": money(net),
        "reason": reason,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        out = build(load(args.input))
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except SystemExit:
        print("FIX: run with --input <file> holding the JSON reply")
        return 1
    except Exception:
        print("FIX: reply could not be processed; output one JSON object with all required keys")
        return 1
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one JSON object with all required keys")
        code = 1
    sys.exit(1 if code else 0)
