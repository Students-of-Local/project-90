import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


class Fix(Exception):
    pass


def parse_reply(text):
    text = text.strip()
    if not text:
        raise Fix("the reply is empty. Reply with {\"currency\": ..., \"line_items\": [...]}.")
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    a = text.find("{")
    b = text.rfind("}")
    if a != -1 and b > a:
        try:
            return json.loads(text[a:b + 1])
        except Exception:
            pass
    raise Fix("the reply is not valid JSON. Reply with one JSON object only.")


def to_dec(v, where):
    if isinstance(v, bool):
        raise Fix("%s must be a number." % where)
    if isinstance(v, (int, float)):
        try:
            d = Decimal(str(v))
        except InvalidOperation:
            raise Fix("%s must be a number." % where)
    elif isinstance(v, str):
        s = v.replace(",", "").strip()
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise Fix("%s must be a plain number, got %r." % (where, v))
    else:
        raise Fix("%s must be a number." % where)
    if not d.is_finite():
        raise Fix("%s must be a finite number." % where)
    return d


def out_num(d):
    if d == d.to_integral_value():
        return int(d)
    return float(d)


def compute(data):
    if not isinstance(data, dict):
        raise Fix("the reply must be a JSON object with currency and line_items.")
    cur = data.get("currency")
    if cur not in ("USD", "EUR", "GBP"):
        raise Fix("currency must be one of USD, EUR, GBP (copy it from the header).")
    items = data.get("line_items")
    if not isinstance(items, list) or not items:
        raise Fix("line_items must be a non-empty list of {\"planned\": n, \"disbursed\": n}.")
    tp = Decimal(0)
    td = Decimal(0)
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            raise Fix("line_items[%d] must be an object with planned and disbursed." % i)
        if "planned" not in it or "disbursed" not in it:
            raise Fix("line_items[%d] needs both planned and disbursed." % i)
        tp += to_dec(it["planned"], "line_items[%d].planned" % i)
        td += to_dec(it["disbursed"], "line_items[%d].disbursed" % i)
    if tp == 0:
        raise Fix("total planned is 0; check that planned amounts were copied correctly.")
    pct = (td / tp * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "currency": cur,
        "total_planned": out_num(tp),
        "total_disbursed": out_num(td),
        "remaining_balance": out_num(tp - td),
        "percent_used": float(pct) if pct != pct.to_integral_value() else int(pct),
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        res = compute(parse_reply(text))
        print(json.dumps(res))
        return 0
    except Fix as e:
        print("FIX: " + str(e))
        return 1
    except BaseException as e:
        print("FIX: could not process the reply (%s). Reply with {\"currency\": ..., \"line_items\": [...]}." % type(e).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
