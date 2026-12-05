from __future__ import annotations

import argparse
import json
import re
import sys

REASONS = [
    "meets_standard",
    "late_payments_exceed_limit",
    "missed_payments_exceed_limit",
    "utilization_too_high",
    "insufficient_history",
    "derogatory_marks_present",
]


def fail(msg):
    print("FIX: " + msg)
    return 1


def parse(text):
    t = text.strip()
    if not t:
        raise ValueError("reply is empty; output one JSON object")
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    try:
        obj = json.loads(t)
    except Exception:
        raise ValueError("reply is not valid JSON; output one JSON object only")
    if not isinstance(obj, dict):
        raise ValueError("reply must be a JSON object")
    return obj


def get_int(obj, key):
    if key not in obj:
        raise ValueError("missing key %s" % key)
    v = obj[key]
    if isinstance(v, bool):
        raise ValueError("%s must be an integer" % key)
    if isinstance(v, float) and v == int(v):
        v = int(v)
    if not isinstance(v, int):
        raise ValueError("%s must be an integer number (no quotes)" % key)
    return v


def compute(obj):
    name = obj.get("customer_name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("customer_name must be a non-empty string copied from the record")
    late = get_int(obj, "late_payments_90d")
    missed = get_int(obj, "missed_payments_12m")
    months = get_int(obj, "months_history")
    derog = get_int(obj, "derogatory_marks")
    if "utilization_pct" not in obj:
        raise ValueError("missing key utilization_pct")
    util = obj["utilization_pct"]
    if isinstance(util, bool) or not isinstance(util, (int, float)):
        raise ValueError("utilization_pct must be a number (no quotes, no % sign)")
    std = obj.get("standard")
    if std not in ("strict", "standard"):
        raise ValueError("standard must be \"strict\" or \"standard\"")
    if obj.get("decision") not in ("approve", "deny"):
        raise ValueError("decision must be \"approve\" or \"deny\"")
    if obj.get("reason") not in REASONS:
        raise ValueError("reason must be one of the listed reason values")
    strict = std == "strict"
    if derog >= 1:
        d, r = "deny", "derogatory_marks_present"
    elif months < 24:
        d, r = "deny", "insufficient_history"
    elif late > (0 if strict else 1):
        d, r = "deny", "late_payments_exceed_limit"
    elif missed > (0 if strict else 2):
        d, r = "deny", "missed_payments_exceed_limit"
    elif util > (35 if strict else 60):
        d, r = "deny", "utilization_too_high"
    else:
        d, r = "approve", "meets_standard"
    return {"customer_name": name, "decision": d, "reason": r}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = compute(parse(text))
        print(json.dumps(out))
        return 0
    except SystemExit:
        return fail("run with --input <file>")
    except ValueError as e:
        return fail(str(e))
    except Exception as e:
        return fail("could not process reply: %s" % type(e).__name__)


if __name__ == "__main__":
    code = main()
    sys.exit(0 if code == 0 else 1)
