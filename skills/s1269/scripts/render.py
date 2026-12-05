import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

REQUIRED = ["policy_number", "change_type", "new_limit_usd", "new_deductible_usd", "rate_change_percent", "current_annual_usd"]
CHANGE_TYPES = {
    "coverage_increase", "coverage_decrease", "add_driver", "remove_driver",
    "address_change", "vehicle_change", "no_change",
}


def money(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def num(v):
    if isinstance(v, bool):
        raise ValueError("bool")
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("$", "").replace("%", "").strip()
    return float(s)


def main():
    try:
        path = sys.argv[sys.argv.index("--input") + 1]
        raw = open(path, encoding="utf-8").read()
    except Exception:
        fail("could not read reply input")
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        fail("reply must be one JSON object")
    try:
        data = json.loads(m.group(0))
    except Exception:
        fail("reply is not valid JSON")
    if not isinstance(data, dict):
        fail("reply must be a JSON object")
    for k in REQUIRED:
        if k not in data:
            fail("missing field " + k)
    ct = str(data["change_type"])
    if ct not in CHANGE_TYPES:
        fail("change_type must be one of the listed values")
    try:
        cur = num(data["current_annual_usd"])
        rate = num(data["rate_change_percent"])
        limit = int(num(data["new_limit_usd"]))
        ded = int(num(data["new_deductible_usd"]))
    except Exception:
        fail("numeric fields must be plain numbers without words or symbols")
    try:
        new_prem = money(cur * (1 + rate / 100.0))
        diff = money(new_prem - cur)
        out = {
            "policy_number": str(data["policy_number"]),
            "change_needed": "no" if ct == "no_change" else "yes",
            "change_type": ct,
            "new_limit_usd": limit,
            "new_deductible_usd": ded,
            "new_annual_premium_usd": new_prem,
            "premium_difference_usd": diff,
        }
        print(json.dumps(out))
    except Exception:
        fail("could not compute result; check numeric fields")


try:
    main()
except SystemExit:
    raise
except Exception:
    print("FIX: unexpected error; reply with one valid JSON object")
    sys.exit(1)
