import json
import re
import sys
from decimal import Decimal, InvalidOperation


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def extract(raw):
    text = raw.strip()
    if not text:
        fail("empty reply; output one JSON object with property_name, parcel_id, measured, limit")
    try:
        return json.loads(text)
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except Exception:
            pass
    fail("reply must be one JSON object with property_name, parcel_id, measured, limit")


def num(data, key):
    val = data.get(key)
    if isinstance(val, bool):
        fail("field " + key + " must be a plain number")
    if isinstance(val, (int, float)):
        try:
            d = Decimal(repr(val))
        except InvalidOperation:
            fail("field " + key + " must be a plain number")
    elif isinstance(val, str):
        s = val.strip().replace(",", "")
        m = re.match(r"^-?\d+(\.\d+)?", s)
        if not m:
            fail("field " + key + " must be a plain number without commas or units")
        d = Decimal(m.group(0))
    else:
        fail("field " + key + " must be a plain number")
    if not d.is_finite():
        fail("field " + key + " must be a finite number")
    return d


def tonum(d):
    if d == d.to_integral_value():
        return int(d)
    return float(d)


def run():
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != "--input":
        fail("expected --input <file>")
    try:
        with open(args[1], "r", encoding="utf-8") as fh:
            raw = fh.read()
    except Exception as exc:
        fail("could not read input file: " + str(exc))
    data = extract(raw)
    if not isinstance(data, dict):
        fail("reply must be a JSON object")
    for key in ("property_name", "parcel_id"):
        if not isinstance(data.get(key), str) or not data.get(key).strip():
            fail("missing or empty string field: " + key)
    measured = num(data, "measured")
    limit = num(data, "limit")
    margin = limit - measured
    status = "met" if measured <= limit else "not_met"
    out = {
        "property_name": data["property_name"],
        "parcel_id": data["parcel_id"],
        "compliance_status": status,
        "margin": tonum(margin),
    }
    print(json.dumps(out))
    sys.exit(0)


def main():
    try:
        run()
    except SystemExit:
        raise
    except BaseException as exc:
        print("FIX: could not process reply (" + type(exc).__name__ + "); output one JSON object with property_name, parcel_id, measured, limit")
        sys.exit(1)


if __name__ == "__main__":
    main()
