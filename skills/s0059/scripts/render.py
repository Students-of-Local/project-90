from __future__ import annotations

import argparse
import json
import re
import sys

METRICS = {"use", "demand", "quality"}
UNITS = {"mgd": "mgd", "mg/l": "mg/L", "ntu": "NTU", "million gallons": "mgd"}


class Bad(Exception):
    pass


def parse(text):
    text = text.strip()
    if not text:
        raise Bad("reply is empty; output one JSON object with area, metric, reading, unit, limit")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except Exception:
        s, e = text.find("{"), text.rfind("}")
        if s < 0 or e <= s:
            raise Bad("reply is not valid JSON; output one raw JSON object")
        try:
            obj = json.loads(text[s:e + 1])
        except Exception:
            raise Bad("reply is not valid JSON; output one raw JSON object")
    if not isinstance(obj, dict):
        raise Bad("reply must be a JSON object")
    return obj


def num(obj, key):
    if key not in obj:
        raise Bad("missing key '%s'" % key)
    v = obj[key]
    if isinstance(v, bool):
        raise Bad("'%s' must be a number" % key)
    if isinstance(v, str):
        try:
            v = float(v.strip())
        except Exception:
            raise Bad("'%s' must be a JSON number" % key)
    if not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf")):
        raise Bad("'%s' must be a finite JSON number" % key)
    return float(v)


def build(obj):
    area = obj.get("area")
    if not isinstance(area, str) or not area.strip():
        raise Bad("'area' must be a non-empty string copied from the input")
    metric = obj.get("metric")
    if not isinstance(metric, str) or metric.strip().lower() not in METRICS:
        raise Bad("'metric' must be one of use, demand, quality")
    unit = obj.get("unit")
    if not isinstance(unit, str) or unit.strip().lower() not in UNITS:
        raise Bad("'unit' must be one of mgd, mg/L, NTU")
    reading = num(obj, "reading")
    limit = num(obj, "limit")
    status = "exceeds_limit" if reading > limit else "within_limit"
    return {
        "area": area.strip(),
        "metric": metric.strip().lower(),
        "reading": reading,
        "unit": UNITS[unit.strip().lower()],
        "status": status,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = build(parse(text))
        print(json.dumps(out))
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except BaseException as e:
        print("FIX: could not process reply (%s); output one JSON object with area, metric, reading, unit, limit" % type(e).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
