from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal

UNITS = ["mg/L", "ug/mL", "ng/mL", "%", "cells/uL", "U/L", "mmol/L"]
KEYS = ["sample_id", "collection_date", "analyte", "value", "reference_max", "unit", "status"]


class Bad(Exception):
    pass


def num(d, k):
    v = d.get(k)
    if isinstance(v, bool):
        raise Bad(k + " must be a number")
    if isinstance(v, str):
        try:
            v = float(v.replace(",", "").strip())
        except ValueError:
            raise Bad(k + " must be a plain number, not text")
    if not isinstance(v, (int, float)):
        raise Bad(k + " must be a number")
    if v != v or v in (float("inf"), float("-inf")):
        raise Bad(k + " must be a finite number")
    return v


def clean_num(v):
    if isinstance(v, float) and v == int(v):
        return int(v)
    return v


def load(path):
    with open(path, encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        raise Bad("the reply is empty; output one JSON object")
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if m:
        text = m.group(1)
    try:
        d = json.loads(text)
    except Exception:
        raise Bad("the reply is not valid JSON; output only one JSON object")
    if not isinstance(d, dict):
        raise Bad("the reply must be a JSON object")
    return d


def build(d):
    missing = [k for k in KEYS if k not in d]
    if missing:
        raise Bad("missing keys: " + ", ".join(missing))
    extra = [k for k in d if k not in KEYS]
    if extra:
        raise Bad("remove extra keys: " + ", ".join(extra))
    for k in ("sample_id", "analyte"):
        if not isinstance(d[k], str) or not d[k].strip():
            raise Bad(k + " must be a non-empty string copied from the record")
    cd = d["collection_date"]
    if not isinstance(cd, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", cd):
        raise Bad("collection_date must look like YYYY-MM-DD")
    try:
        date(int(cd[:4]), int(cd[5:7]), int(cd[8:]))
    except ValueError:
        raise Bad("collection_date is not a real date")
    if d["unit"] not in UNITS:
        raise Bad("unit must be one of " + ", ".join(UNITS))
    if d["status"] not in ("entered", "flagged"):
        raise Bad("status must be entered or flagged")
    value = num(d, "value")
    ref = num(d, "reference_max")
    status = "flagged" if Decimal(repr(value)) > Decimal(repr(ref)) else "entered"
    out = {
        "sample_id": d["sample_id"],
        "collection_date": cd,
        "analyte": d["analyte"],
        "value": clean_num(value),
        "unit": d["unit"],
        "status": status,
    }
    return json.dumps(out)


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        print(build(load(args.input)))
        return 0
    except Bad as e:
        print("FIX: " + str(e))
        return 1
    except BaseException as e:
        print("FIX: could not read the reply (" + type(e).__name__ + "); output one JSON object with the required keys")
        return 1


if __name__ == "__main__":
    sys.exit(main())
