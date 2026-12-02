from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP


def fail(msg):
    print("FIX: " + msg)
    return 1


def parse(text):
    t = text.strip()
    if not t:
        raise ValueError("reply is empty; output one JSON object")
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except Exception:
        raise ValueError("reply is not valid JSON; output one JSON object only")


def count(obj, key):
    if key not in obj:
        raise ValueError("missing key %s" % key)
    v = obj[key]
    if isinstance(v, bool) or not isinstance(v, int):
        if isinstance(v, float) and v == int(v):
            v = int(v)
        else:
            raise ValueError("%s must be a JSON integer" % key)
    if v < 0:
        raise ValueError("%s must not be negative" % key)
    return v


def build(obj):
    if not isinstance(obj, dict):
        raise ValueError("reply must be a JSON object")
    cid = obj.get("client_id")
    if not isinstance(cid, str) or not cid.strip():
        raise ValueError("client_id must be a non-empty string copied from the input")
    att = count(obj, "sessions_attended")
    sch = count(obj, "sessions_scheduled")
    if sch == 0:
        raise ValueError("sessions_scheduled must be greater than 0")
    consent = obj.get("consent_form")
    if consent not in ("signed", "missing"):
        raise ValueError('consent_form must be "signed" or "missing"')
    intake = obj.get("intake_status")
    if intake not in ("complete", "incomplete"):
        raise ValueError('intake_status must be "complete" or "incomplete"')
    rate = (Decimal(att) * 100 / Decimal(sch)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    rate = float(rate)
    if rate > 100:
        raise ValueError("sessions_attended is larger than sessions_scheduled; re-read the counts")
    return {
        "client_id": cid,
        "attendance_rate": rate,
        "consent_form": consent,
        "intake_status": intake,
        "paperwork_complete": consent == "signed" and intake == "complete",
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
    except SystemExit:
        return fail("call with --input <file>")
    except Exception as e:
        return fail(str(e))


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one valid JSON object")
        code = 1
    sys.exit(0 if code == 0 else 1)
