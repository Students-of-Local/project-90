from __future__ import annotations

import argparse
import json
import re
import sys


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse_reply(text):
    t = text.strip()
    if not t:
        fail("the reply is empty; output one JSON object with the required keys.")
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        obj = json.loads(t)
    except Exception:
        fail("the reply is not valid JSON; output exactly one JSON object and nothing else.")
    if not isinstance(obj, dict):
        fail("the reply must be a JSON object.")
    return obj


def num(obj, key):
    if key not in obj:
        fail("missing key '%s'." % key)
    v = obj[key]
    if isinstance(v, bool):
        fail("'%s' must be a number." % key)
    if isinstance(v, str):
        try:
            v = float(v.replace(",", "").strip())
        except Exception:
            fail("'%s' must be a plain number without commas." % key)
    if not isinstance(v, (int, float)):
        fail("'%s' must be a number." % key)
    return float(v)


def text_field(obj, key):
    v = obj.get(key)
    if not isinstance(v, str) or not v.strip():
        fail("'%s' must be a non-empty string copied from the input." % key)
    return v


def yn(obj, key):
    v = obj.get(key)
    if v not in ("yes", "no"):
        fail("'%s' must be the string \"yes\" or \"no\"." % key)
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    try:
        args = ap.parse_args()
    except SystemExit:
        fail("call with --input <file>.")
    try:
        with open(args.input, encoding="utf-8") as f:
            raw = f.read()
    except Exception:
        fail("could not read the reply file.")
    obj = parse_reply(raw)
    site = text_field(obj, "treatment_site")
    organ = text_field(obj, "organ_at_risk")
    dose = num(obj, "prescribed_dose_cgy")
    limit = num(obj, "organ_dose_limit_cgy")
    wedge = num(obj, "wedge_angle_deg")
    irregular = yn(obj, "surface_contour_irregular")
    yn(obj, "shielding_required")
    if dose <= 0:
        fail("'prescribed_dose_cgy' must be greater than 0.")
    shield = limit * 2 < dose
    devices = []
    if irregular == "yes":
        devices.append("compensator")
    if wedge > 0:
        devices.append("wedge_filter")
    if shield:
        devices.append("shield")
    if not devices:
        devices = ["none"]
    out = {
        "treatment_site": site,
        "devices": devices,
        "shielding_required": "yes" if shield else "no",
        "organ_at_risk": organ,
    }
    print(json.dumps(out, ensure_ascii=False))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("FIX: unexpected problem; output one valid JSON object with all required keys.")
        sys.exit(1)
