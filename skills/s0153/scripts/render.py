from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP


class Bad(Exception):
    pass


def to_dec(v, name):
    if isinstance(v, bool):
        raise Bad(name + " must be a number")
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v))
    if isinstance(v, str):
        s = v.replace(",", "").replace("$", "").strip()
        try:
            return Decimal(s)
        except Exception:
            raise Bad(name + " must be a plain number")
    raise Bad(name + " must be a number")


def parse(raw):
    s = raw.strip()
    if not s:
        raise Bad("reply is empty; output the JSON object with lane, lanes, overhead")
    a = s.find("{")
    b = s.rfind("}")
    if a < 0 or b < a:
        raise Bad("reply is not a JSON object")
    try:
        obj = json.loads(s[a:b + 1], parse_float=Decimal)
    except Exception:
        raise Bad("reply is not valid JSON")
    if not isinstance(obj, dict):
        raise Bad("reply must be a JSON object")
    return obj


def q2(d):
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compute(obj):
    lane = obj.get("lane")
    if not isinstance(lane, str) or not lane.strip():
        raise Bad('missing "lane": copy the lane/account name as a string')
    legs = obj.get("lanes")
    if not isinstance(legs, list) or not legs:
        raise Bad('missing "lanes": a list with one {rate_per_mile, miles, loads} object per leg')
    if "overhead" not in obj:
        raise Bad('missing "overhead": the fixed overhead as a number')
    overhead = to_dec(obj["overhead"], "overhead")
    total = Decimal(0)
    loads_sum = Decimal(0)
    prev = None
    for i, leg in enumerate(legs, 1):
        if not isinstance(leg, dict):
            raise Bad("leg %d must be an object" % i)
        for k in ("rate_per_mile", "miles", "loads"):
            if k not in leg:
                raise Bad("leg %d is missing %s" % (i, k))
        r = to_dec(leg["rate_per_mile"], "rate_per_mile")
        m = to_dec(leg["miles"], "miles")
        n = to_dec(leg["loads"], "loads")
        key = (r, m, n)
        if key == prev:
            # an immediately repeated identical leg is an accidental duplicate
            continue
        prev = key
        total += r * m * n
        loads_sum += n
    if loads_sum <= 0:
        raise Bad("total loads must be greater than 0")
    total += overhead
    per = total / loads_sum
    return lane.strip(), q2(total), q2(per)


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            raw = f.read()
        lane, total, per = compute(parse(raw))
        out = {"lane": lane, "total_cost": float(total), "cost_per_load": float(per)}
        print(json.dumps(out))
        return 0
    except Bad as e:
        print("FIX: " + str(e))
        return 1
    except BaseException as e:
        print("FIX: could not process the reply (" + type(e).__name__ + "); output one JSON object with lane, lanes, overhead")
        return 1


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one JSON object with lane, lanes, overhead")
        code = 1
    sys.exit(code)
