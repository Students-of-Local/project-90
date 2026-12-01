import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

CENT = Decimal("0.01")


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def to_dec(v, name):
    if isinstance(v, bool):
        raise ValueError(name + " must be a number")
    if isinstance(v, (int, float)):
        d = Decimal(str(v))
    elif isinstance(v, str):
        s = v.strip().replace(",", "").replace("$", "").replace("%", "").strip()
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise ValueError(name + " must be a number")
    else:
        raise ValueError(name + " must be a number")
    if not d.is_finite():
        raise ValueError(name + " must be a finite number")
    if d < 0:
        raise ValueError(name + " must not be negative")
    return d


def parse(text):
    text = text.strip()
    if not text:
        raise ValueError("reply is empty; output one JSON object")
    try:
        obj = json.loads(text)
    except Exception:
        i = text.find("{")
        j = text.rfind("}")
        if i < 0 or j <= i:
            raise ValueError("reply is not a JSON object")
        try:
            obj = json.loads(text[i:j + 1])
        except Exception:
            raise ValueError("reply is not valid JSON")
    if not isinstance(obj, dict):
        raise ValueError("reply must be a JSON object")
    return obj


def q(d):
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    try:
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        obj = parse(text)
        keys = ["shipment_id", "declared_value", "duty_rate_percent", "tariff_rate_percent"]
        missing = [k for k in keys if k not in obj]
        if missing:
            raise ValueError("missing keys: " + ", ".join(missing) +
                             ". Reply must be {\"shipment_id\", \"declared_value\", \"duty_rate_percent\", \"tariff_rate_percent\"}")
        sid = obj["shipment_id"]
        if not isinstance(sid, str) or not sid.strip():
            raise ValueError("shipment_id must be a non-empty string")
        value = to_dec(obj["declared_value"], "declared_value")
        duty_rate = to_dec(obj["duty_rate_percent"], "duty_rate_percent")
        tariff_rate = to_dec(obj["tariff_rate_percent"], "tariff_rate_percent")
        duty = q(value * duty_rate / Decimal(100))
        tariff = q(value * tariff_rate / Decimal(100))
        total = q(duty + tariff)
        out = {
            "shipment_id": sid.strip(),
            "currency": "USD",
            "assessed_value": float(value),
            "duty_amount": float(duty),
            "tariff_amount": float(tariff),
            "total_payment": float(total),
        }
        print(json.dumps(out))
        sys.exit(0)
    except SystemExit:
        raise
    except BaseException as e:
        fail(str(e) or "could not process the reply")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        sys.exit(1 if e.code not in (0, None) else 0)
    except BaseException:
        print("FIX: could not process the reply; output one JSON object with the four fields")
        sys.exit(1)
