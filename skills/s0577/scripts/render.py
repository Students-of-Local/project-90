from __future__ import annotations

import argparse
import datetime
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

PARAMS = {"stage", "discharge", "precipitation", "water_temperature"}
UNITS = {"ft", "cfs", "in", "degC"}
CATS = {"contractor", "government", "public"}
KEYS = ["station_id", "parameter", "period_start", "period_end", "unit", "readings", "record_count", "mean_value", "recipient_category"]


class Bad(Exception):
    pass


def parse(text):
    t = text.strip()
    if not t:
        raise Bad("the reply is empty; output the JSON object")
    try:
        obj = json.loads(t)
    except Exception:
        a = t.find("{")
        b = t.rfind("}")
        if a < 0 or b <= a:
            raise Bad("the reply is not a JSON object; output only the JSON object")
        try:
            obj = json.loads(t[a:b + 1])
        except Exception:
            raise Bad("the reply is not valid JSON; output only one valid JSON object")
    if not isinstance(obj, dict):
        raise Bad("the reply must be a JSON object")
    return obj


def check_date(obj, key):
    v = obj[key]
    if not isinstance(v, str):
        raise Bad(key + " must be a string YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(v)
    except Exception:
        raise Bad(key + " must be a date written YYYY-MM-DD")


def build(obj):
    for k in KEYS:
        if k not in obj:
            raise Bad("missing key " + k + "; use exactly the keys from the output format")
    for k in obj:
        if k not in KEYS:
            raise Bad("remove extra key " + str(k))
    sid = obj["station_id"]
    if not isinstance(sid, str) or not sid.strip():
        raise Bad("station_id must be the station code copied from the request")
    if obj["parameter"] not in PARAMS:
        raise Bad("parameter must be one of stage, discharge, precipitation, water_temperature")
    if obj["unit"] not in UNITS:
        raise Bad("unit must be one of ft, cfs, in, degC")
    if obj["recipient_category"] not in CATS:
        raise Bad("recipient_category must be one of contractor, government, public")
    d1 = check_date(obj, "period_start")
    d2 = check_date(obj, "period_end")
    if d2 < d1:
        raise Bad("period_end is before period_start; swap or recheck the dates")
    rd = obj["readings"]
    if not isinstance(rd, list) or not rd:
        raise Bad("readings must be a non-empty list of numbers copied from the request")
    vals = []
    for x in rd:
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            raise Bad("every reading must be a number (no quotes, no commas)")
        vals.append(Decimal(repr(x)) if isinstance(x, float) else Decimal(x))
    mean = (sum(vals) / Decimal(len(vals))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "station_id": sid.strip(),
        "parameter": obj["parameter"],
        "period_start": obj["period_start"],
        "period_end": obj["period_end"],
        "unit": obj["unit"],
        "record_count": len(vals),
        "mean_value": float(mean),
        "recipient_category": obj["recipient_category"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    try:
        args = ap.parse_args()
    except SystemExit:
        print("FIX: run with --input <file>")
        return 1
    try:
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        rec = build(parse(text))
    except Bad as e:
        print("FIX: " + str(e))
        return 1
    except Exception as e:
        print("FIX: could not process the reply; output one valid JSON object as specified")
        return 1
    print(json.dumps(rec))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: could not process the reply; output one valid JSON object as specified")
        code = 1
    sys.exit(1 if code else 0)
