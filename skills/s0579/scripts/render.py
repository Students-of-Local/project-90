import argparse
import json
import re
import sys
from decimal import Decimal


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def load(text):
    text = text.strip()
    if not text:
        fail("reply is empty; output one JSON object with eligible, monthly_income, income_limit, reason.")
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    fail("reply is not valid JSON; output one JSON object with eligible, monthly_income, income_limit, reason.")


def num(d, key):
    if key not in d:
        fail("missing key " + key + "; copy the number from the input.")
    v = d[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        fail(key + " must be a plain JSON number (no quotes, no $).")
    return v


def clean(v):
    if isinstance(v, float) and v == int(v):
        return int(v)
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    try:
        args = ap.parse_args()
    except SystemExit:
        print("FIX: missing --input argument.")
        sys.exit(1)
    try:
        with open(args.input, encoding="utf-8") as f:
            raw = f.read()
    except Exception:
        fail("could not read the reply file.")
    d = load(raw)
    if not isinstance(d, dict):
        fail("reply must be a JSON object.")
    inc = num(d, "monthly_income")
    lim = num(d, "income_limit")
    ok = Decimal(str(inc)) <= Decimal(str(lim))
    out = {
        "eligible": ok,
        "monthly_income": clean(inc),
        "income_limit": clean(lim),
        "reason": "income_at_or_below_limit" if ok else "income_above_limit",
    }
    print(json.dumps(out))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("FIX: could not process the reply; output one JSON object with eligible, monthly_income, income_limit, reason.")
        sys.exit(1)
