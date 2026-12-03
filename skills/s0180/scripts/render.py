from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

INT_FIELDS = ["units_shipped", "complaints", "inspections_total",
              "inspections_on_time", "deviations", "deviation_target"]
NUM_FIELDS = ["complaint_target_per_1000", "on_time_target_percent"]


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def to_dec(name, v):
    if isinstance(v, bool):
        fail(name + " must be a number")
    if isinstance(v, (int, float)):
        s = str(v)
    elif isinstance(v, str):
        s = v.strip().replace(",", "").rstrip("%").strip()
    else:
        fail(name + " must be a number")
    try:
        d = Decimal(s)
    except (InvalidOperation, ValueError):
        fail(name + " must be a number")
    if not d.is_finite():
        fail(name + " must be a finite number")
    return d


def parse(text):
    t = text.strip()
    if not t:
        fail("reply is empty; return the JSON object with the 8 register numbers")
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        obj = json.loads(t)
    except Exception:
        fail("reply is not valid JSON; return one JSON object only")
    if not isinstance(obj, dict):
        fail("reply must be a JSON object")
    return obj


def q(d, places):
    return d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    try:
        args = ap.parse_args()
    except SystemExit:
        fail("call with --input <file>")
    try:
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
    except Exception:
        fail("cannot read the reply file")
    obj = parse(text)
    vals = {}
    for k in INT_FIELDS + NUM_FIELDS:
        if k not in obj:
            fail("missing key " + k + "; include all 8 register numbers")
        vals[k] = to_dec(k, obj[k])
    for k in INT_FIELDS:
        if vals[k] != vals[k].to_integral_value() or vals[k] < 0:
            fail(k + " must be a non-negative integer")
    if vals["units_shipped"] <= 0:
        fail("units_shipped must be greater than 0")
    if vals["inspections_total"] <= 0:
        fail("inspections_total must be greater than 0")

    rate = q(vals["complaints"] * 1000 / vals["units_shipped"], 2)
    pct = q(vals["inspections_on_time"] * 100 / vals["inspections_total"], 1)
    dev = int(vals["deviations"])

    metrics = [
        {"metric_name": "complaint_rate", "value": float(rate),
         "status": "meets_target" if rate <= vals["complaint_target_per_1000"] else "below_target"},
        {"metric_name": "on_time_inspection_percent", "value": float(pct),
         "status": "meets_target" if pct >= vals["on_time_target_percent"] else "below_target"},
        {"metric_name": "deviation_count", "value": dev,
         "status": "meets_target" if vals["deviations"] <= vals["deviation_target"] else "below_target"},
    ]
    print(json.dumps({"metrics": metrics}))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("FIX: reply could not be processed; return one JSON object with the 8 register numbers")
        sys.exit(1)
