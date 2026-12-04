from __future__ import annotations

import argparse
import json
import re
import sys

KEYS = ["account_holder", "account_type", "opening_deposit_dollars",
        "entry_status", "filing_location", "related_forms"]
TYPES = ["checking", "savings", "certificate", "money_market"]
STATUS = ["complete", "incomplete"]
LOC = ["new_accounts_drawer", "hold_for_review", "archive"]


def fail(msg):
    print("FIX: " + msg)
    return 1


def load(text):
    t = text.strip()
    m = re.match(r"^```[a-zA-Z]*\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    return json.loads(t)


def check(d):
    if not isinstance(d, dict):
        return "reply must be one JSON object"
    for k in KEYS:
        if k not in d:
            return "missing key " + k
    for k in d:
        if k not in KEYS:
            return "remove extra key " + str(k)
    h = d["account_holder"]
    if not isinstance(h, str) or not h.strip():
        return "account_holder must be the holder name string copied from the packet"
    if d["account_type"] not in TYPES:
        return "account_type must be one of " + ", ".join(TYPES)
    dep = d["opening_deposit_dollars"]
    if isinstance(dep, bool) or not isinstance(dep, int) or dep < 0:
        return "opening_deposit_dollars must be a whole number without commas, for example 233000"
    if d["entry_status"] not in STATUS:
        return "entry_status must be complete or incomplete"
    if d["filing_location"] not in LOC:
        return "filing_location must be one of " + ", ".join(LOC)
    forms = d["related_forms"]
    if not isinstance(forms, list):
        return "related_forms must be a list"
    for f in forms:
        if not isinstance(f, dict) or set(f.keys()) != {"form_name", "form_number"}:
            return "each related_forms item needs exactly form_name and form_number"
        if not isinstance(f["form_name"], str) or not isinstance(f["form_number"], str):
            return "form_name and form_number must be strings"
        if not f["form_name"].strip() or not f["form_number"].strip():
            return "form_name and form_number must not be empty"
    return None


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
        if not text.strip():
            return fail("reply was empty; output the JSON object")
        try:
            d = load(text)
        except Exception:
            return fail("reply is not valid JSON; output one JSON object only")
        err = check(d)
        if err:
            return fail(err)
        out = {k: d[k] for k in KEYS}
        # filing location is fully determined by entry_status
        out["filing_location"] = ("new_accounts_drawer"
                                  if d["entry_status"] == "complete"
                                  else "hold_for_review")
        out["related_forms"] = [
            {"form_name": f["form_name"], "form_number": f["form_number"]}
            for f in d["related_forms"]
        ]
        print(json.dumps(out))
        return 0
    except SystemExit:
        return 1
    except Exception:
        return fail("could not process the reply; output one valid JSON object")


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: could not process the reply; output one valid JSON object")
        code = 1
    sys.exit(1 if code else 0)
