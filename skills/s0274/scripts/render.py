import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse_json(text):
    text = text.strip()
    if not text:
        fail("the reply is empty; answer with one JSON object with lower_limit, upper_limit and records.")
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        while lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    a = text.find("{")
    b = text.rfind("}")
    if a >= 0 and b > a:
        try:
            return json.loads(text[a:b + 1])
        except Exception:
            pass
    fail("the reply is not valid JSON; answer with one JSON object with lower_limit, upper_limit and records.")


def num(v, name):
    if isinstance(v, bool):
        fail(name + " must be a number.")
    if isinstance(v, (int, float)):
        try:
            return Decimal(str(v))
        except InvalidOperation:
            fail(name + " must be a number.")
    if isinstance(v, str):
        try:
            d = Decimal(v.strip())
            if d.is_finite():
                return d
        except InvalidOperation:
            pass
    fail(name + " must be a number.")


def q2(d):
    r = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    f = float(r)
    if f == 0:
        f = 0.0
    return f


def build(data):
    if not isinstance(data, dict):
        fail("the reply must be a JSON object with lower_limit, upper_limit and records.")
    for k in ("lower_limit", "upper_limit", "records"):
        if k not in data:
            fail("missing key '" + k + "'; the reply needs lower_limit, upper_limit and records.")
    lo = num(data["lower_limit"], "lower_limit")
    hi = num(data["upper_limit"], "upper_limit")
    if lo > hi:
        lo, hi = hi, lo
    recs = data["records"]
    if not isinstance(recs, list) or not recs:
        fail("records must be a non-empty list with one entry per input record.")
    seen = set()
    out = []
    tw = Decimal(0)
    sv = Decimal(0)
    valid = 0
    for i, r in enumerate(recs):
        if not isinstance(r, dict):
            fail("records[%d] must be an object with id, value, weight." % i)
        for k in ("id", "value", "weight"):
            if k not in r:
                fail("records[%d] is missing '%s'." % (i, k))
        rid = r["id"]
        if isinstance(rid, bool) or not isinstance(rid, (str, int, float)):
            fail("records[%d].id must be a string." % i)
        rid = str(rid)
        v = num(r["value"], "records[%d].value" % i)
        w = num(r["weight"], "records[%d].weight" % i)
        if rid in seen:
            st = "duplicate_id"
        elif v < lo or v > hi:
            st = "out_of_range"
        else:
            st = "ok"
        seen.add(rid)
        if st == "ok":
            valid += 1
            tw += w
            sv += v * w
        out.append({"id": rid, "status": st})
    if valid > 0 and tw != 0:
        mean = q2(sv / tw)
    else:
        mean = 0.0
    return {
        "records": out,
        "valid_count": valid,
        "excluded_count": len(out) - valid,
        "total_weight": q2(tw) if valid > 0 else 0.0,
        "weighted_mean": mean,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        try:
            with open(args.input, encoding="utf-8") as f:
                text = f.read()
        except Exception:
            fail("could not read the reply file.")
        data = parse_json(text)
        result = build(data)
        print(json.dumps(result))
        sys.exit(0)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        sys.exit(0 if code == 0 else 1)
    except BaseException:
        print("FIX: could not process the reply; answer with one JSON object with lower_limit, upper_limit and records.")
        sys.exit(1)


if __name__ == "__main__":
    main()
