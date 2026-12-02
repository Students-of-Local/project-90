from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


class Bad(Exception):
    pass


def load(text):
    text = (text or "").strip()
    if not text:
        raise Bad("reply is empty; output one JSON object with a parts array")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except Exception:
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a:
            raise Bad("reply is not valid JSON; output one JSON object only")
        try:
            obj = json.loads(text[a:b + 1])
        except Exception:
            raise Bad("reply is not valid JSON; output one JSON object only")
    if not isinstance(obj, dict):
        raise Bad("reply must be a JSON object with a parts array")
    return obj


def num(v, name, idx):
    if isinstance(v, bool):
        raise Bad("parts[%d].%s must be a number" % (idx, name))
    if isinstance(v, str):
        v = re.sub(r"[,$\s]|USD", "", v)
    try:
        d = Decimal(str(v))
    except (InvalidOperation, ValueError):
        raise Bad("parts[%d].%s must be a plain number" % (idx, name))
    if not d.is_finite():
        raise Bad("parts[%d].%s must be a plain number" % (idx, name))
    return d


def whole(v, name, idx):
    d = num(v, name, idx)
    if d != d.to_integral_value():
        raise Bad("parts[%d].%s must be a whole number" % (idx, name))
    return int(d)


def run(raw):
    obj = load(raw)
    parts = obj.get("parts")
    if not isinstance(parts, list) or not parts:
        raise Bad("missing parts: output {\"parts\": [ ... ]} with one entry per ledger part")
    out = []
    total = Decimal("0")
    for i, p in enumerate(parts):
        if not isinstance(p, dict):
            raise Bad("parts[%d] must be an object" % i)
        for k in ("part_name", "opening_stock", "received", "consumed",
                  "reorder_threshold", "reorder_qty", "unit_price"):
            if k not in p:
                raise Bad("parts[%d] is missing %s" % (i, k))
        name = p["part_name"]
        if not isinstance(name, str) or not name.strip():
            raise Bad("parts[%d].part_name must be the part name text" % i)
        name = name.strip()
        op = whole(p["opening_stock"], "opening_stock", i)
        rc = whole(p["received"], "received", i)
        cs = whole(p["consumed"], "consumed", i)
        th = whole(p["reorder_threshold"], "reorder_threshold", i)
        rq = whole(p["reorder_qty"], "reorder_qty", i)
        pr = num(p["unit_price"], "unit_price", i)
        if min(op, rc, cs, th, rq) < 0 or pr < 0:
            raise Bad("parts[%d] has a negative number; copy plain positive numbers from the ledger" % i)
        on_hand = op + rc - cs
        needed = on_hand <= th
        qty = rq if needed else 0
        total += pr * qty
        out.append({"part_name": name, "on_hand": on_hand,
                    "order_needed": needed, "order_quantity": qty})
    total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return json.dumps({"parts": out, "total_order_cost": float(total)})


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            raw = f.read()
        print(run(raw))
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except BaseException as e:
        print("FIX: could not read the reply (%s); output one JSON object with a parts array" % type(e).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
