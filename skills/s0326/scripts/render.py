#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

INT_FIELDS = ["items_total", "items_completed", "items_on_time", "queries_open"]


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse(text):
    t = text.strip()
    if t.startswith("```"):
        lines = t.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    if not t:
        fail("reply is empty; answer with one JSON object with the required keys.")
    try:
        return json.loads(t)
    except Exception:
        fail("reply is not valid JSON; answer with exactly one JSON object and no prose.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    try:
        args = ap.parse_args()
    except SystemExit:
        fail("missing --input argument.")
    try:
        with open(args.input, encoding="utf-8") as f:
            raw = f.read()
    except Exception:
        fail("could not read the reply file.")
    d = parse(raw)
    if not isinstance(d, dict):
        fail("reply must be a JSON object.")
    required = ["study", "items_total", "items_completed", "items_on_time",
                "on_time_target_pct", "queries_open", "quality_status"]
    missing = [k for k in required if k not in d]
    if missing:
        fail("missing keys: " + ", ".join(missing) + ".")
    if not isinstance(d["study"], str) or not d["study"].strip():
        fail("study must be the non-empty study name string copied from the header.")
    for k in INT_FIELDS:
        v = d[k]
        if isinstance(v, bool) or not isinstance(v, int):
            fail(k + " must be an integer without quotes.")
        if v < 0:
            fail(k + " must not be negative.")
    tgt = d["on_time_target_pct"]
    if isinstance(tgt, bool) or not isinstance(tgt, (int, float)):
        fail("on_time_target_pct must be a number without quotes, e.g. 95.0.")
    if d["quality_status"] not in ("compliant", "non_compliant"):
        fail("quality_status must be compliant or non_compliant.")
    comp = d["items_completed"]
    ont = d["items_on_time"]
    if ont > comp:
        fail("items_on_time cannot exceed items_completed; re-read the 'Completed on or before due date' line.")
    if comp > d["items_total"]:
        fail("items_completed cannot exceed items_total; re-read the counts.")
    if comp == 0:
        rate = Decimal("0.0")
    else:
        rate = (Decimal(ont) * Decimal(100) / Decimal(comp)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP)
    rate_f = float(rate)
    prod = "compliant" if rate >= Decimal(str(tgt)) else "non_compliant"
    out = {
        "study": d["study"].strip(),
        "items_completed": comp,
        "items_total": d["items_total"],
        "items_on_time": ont,
        "on_time_target_pct": float(tgt),
        "on_time_rate_pct": rate_f,
        "queries_open": d["queries_open"],
        "quality_status": d["quality_status"],
        "productivity_status": prod,
    }
    print(json.dumps(out))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("FIX: unexpected problem with the reply; answer with one JSON object with the required keys.")
        sys.exit(1)
