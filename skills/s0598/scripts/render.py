from __future__ import annotations

import argparse
import json
import re
import sys

REQUIRED = ["commitment_no", "parcel_id", "vested_owner", "policy_amount",
            "exceptions", "requirements", "status"]


def fail(msg):
    print("FIX: " + msg)
    return 1


def clean_item(s):
    s = re.sub(r"\s+", " ", s).strip()
    if s.endswith("."):
        s = s[:-1].rstrip()
    return s


def parse_amount(amt):
    if isinstance(amt, bool):
        return None
    if isinstance(amt, int):
        return amt
    if isinstance(amt, float):
        if amt == int(amt):
            return int(amt)
        return None
    if isinstance(amt, str):
        t = amt.strip().replace("$", "").replace(",", "").replace(" ", "")
        if re.fullmatch(r"\d+(\.0+)?", t):
            return int(t.split(".")[0])
    return None


def run(path):
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
    except Exception as e:
        return fail("could not read reply: %s" % e)
    text = raw.strip()
    if not text:
        return fail("empty reply; output one JSON object with keys %s" % ", ".join(REQUIRED))
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if m:
        text = m.group(1)
    try:
        obj = json.loads(text)
    except Exception:
        return fail("reply is not valid JSON; output one JSON object only")
    if not isinstance(obj, dict):
        return fail("reply must be a JSON object")
    missing = [k for k in REQUIRED if k not in obj]
    if missing:
        return fail("missing keys: %s" % ", ".join(missing))
    extra = [k for k in obj if k not in REQUIRED]
    if extra:
        return fail("remove extra keys: %s" % ", ".join(extra))
    for k in ("commitment_no", "parcel_id", "vested_owner"):
        if not isinstance(obj[k], str) or not obj[k].strip():
            return fail("%s must be a non-empty string copied from the input" % k)
    amt = parse_amount(obj["policy_amount"])
    if amt is None:
        return fail("policy_amount must be a plain integer with no commas, e.g. 233000")
    for k in ("exceptions", "requirements"):
        v = obj[k]
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            return fail("%s must be a list of strings" % k)
    if obj["status"] not in ("clear", "open_items"):
        return fail("status must be exactly clear or open_items")
    out = {
        "commitment_no": obj["commitment_no"].strip(),
        "parcel_id": obj["parcel_id"].strip(),
        "vested_owner": obj["vested_owner"].strip().rstrip(".").strip(),
        "policy_amount": amt,
        "exceptions": [clean_item(x) for x in obj["exceptions"]],
        "requirements": [clean_item(x) for x in obj["requirements"]],
        "status": obj["status"],
    }
    print(json.dumps(out))
    return 0


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        return run(args.input)
    except SystemExit:
        return fail("call with --input <file>")
    except Exception as e:
        return fail("unexpected error: %s" % e)


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; resend one valid JSON object")
        code = 1
    sys.exit(0 if code == 0 else 1)
