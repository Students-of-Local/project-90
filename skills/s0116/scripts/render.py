#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

CONSTRUCTION = {"masonry": 0, "metal": 5, "frame": 15}
OCCUPANCY = {"office": 0, "retail": 5, "warehouse": 10, "restaurant": 20}
FLOOD = ("in_flood_zone", "not_in_flood_zone")


class Bad(Exception):
    pass


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse(text):
    t = text.strip()
    if not t:
        raise Bad("the reply is empty; reply with one JSON object with the 9 fact keys.")
    m = re.match(r"^```[a-zA-Z]*\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    try:
        obj = json.loads(t)
    except Exception:
        raise Bad("the reply is not valid JSON; reply with one JSON object and no other text.")
    if not isinstance(obj, dict):
        raise Bad("the reply must be a JSON object.")
    return obj


def get_str(o, k):
    v = o.get(k)
    if not isinstance(v, str) or not v.strip():
        raise Bad("field %s is missing or not a non-empty string." % k)
    return v.strip()


def get_int(o, k, lo=0, hi=None):
    v = o.get(k)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Bad("field %s must be a whole number (no quotes, no commas)." % k)
    if isinstance(v, float):
        if v != int(v):
            raise Bad("field %s must be a whole number." % k)
        v = int(v)
    if v < lo or (hi is not None and v > hi):
        raise Bad("field %s is out of range." % k)
    return v


def get_num(o, k):
    v = o.get(k)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Bad("field %s must be a plain number (no $, no commas, no quotes)." % k)
    if v < 0:
        raise Bad("field %s must not be negative." % k)
    return v


def q(x, places):
    return x.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def compute(o):
    policy_no = get_str(o, "policy_no")
    insured = get_str(o, "insured")
    if insured.endswith("."):
        insured = insured[:-1].rstrip()
    cons = o.get("construction")
    if cons not in CONSTRUCTION:
        raise Bad("construction must be one of masonry, frame, metal.")
    occ = o.get("occupancy")
    if occ not in OCCUPANCY:
        raise Bad("occupancy must be one of office, retail, warehouse, restaurant.")
    pc = get_int(o, "protection_class", 1, 10)
    losses = get_int(o, "loss_count", 0)
    flood = o.get("flood_zone")
    if flood not in FLOOD:
        raise Bad("flood_zone must be in_flood_zone or not_in_flood_zone.")
    limit = get_int(o, "coverage_limit", 0)
    base = get_num(o, "base_premium")

    pts = CONSTRUCTION[cons] + OCCUPANCY[occ]
    pts += 0 if pc <= 4 else (10 if pc <= 7 else 20)
    pts += 0 if losses == 0 else (10 if losses == 1 else (25 if losses == 2 else 40))

    if pts < 30:
        cls, lf, pf = "standard", Decimal("1"), Decimal("1")
    elif pts < 60:
        cls, lf, pf = "substandard_moderate", Decimal("0.85"), Decimal("1.20")
    else:
        cls, lf, pf = "substandard_severe", Decimal("0.70"), Decimal("1.40")

    new_limit = int(q(Decimal(limit) * lf, "1"))
    new_prem = q(Decimal(str(base)) * pf, "0.01")

    end = []
    if cls != "standard":
        end.append("coinsurance_90")
    if cons == "frame":
        end.append("wind_hail_deductible")
    if flood == "in_flood_zone":
        end.append("flood_exclusion")
    if occ == "restaurant":
        end.append("cooking_suppression_warranty")
    if losses >= 2:
        end.append("loss_control_plan")

    return {
        "policy_no": policy_no,
        "insured": insured,
        "risk_points": pts,
        "risk_class": cls,
        "revised_limit": new_limit,
        "revised_premium": float(new_prem),
        "endorsements": end,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input")
        args, _ = ap.parse_known_args()
        if not args.input:
            fail("no input file given.")
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = compute(parse(text))
    except Bad as e:
        fail(str(e))
    except SystemExit as e:
        if e.code == 0:
            raise
        fail("could not read the reply.")
    except Exception:
        fail("the reply could not be processed; reply with one JSON object with the 9 fact keys.")
    print(json.dumps(out))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        print("FIX: the reply could not be processed.")
        sys.exit(1)
