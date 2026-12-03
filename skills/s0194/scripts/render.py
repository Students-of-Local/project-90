import argparse
import json
import re
import sys
from datetime import date, timedelta

SUMMARIES = [
    "general fund gift received",
    "capital campaign gift received",
    "scholarship gift received",
    "program gift received",
]
METHODS = ["mail", "email"]
KEYS = ["salutation", "gift_summary", "send_date", "delivery_method", "signature"]


class Bad(Exception):
    pass


def parse(text):
    t = text.strip()
    if not t:
        raise Bad("reply is empty; output one JSON object with the required keys")
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except Exception:
        raise Bad("reply is not valid JSON; output only one JSON object")


def text_field(obj, key, where):
    v = obj.get(key)
    if not isinstance(v, str) or not v.strip():
        raise Bad("%s must be a non-empty string copied from the input" % where)
    return v


def build(data):
    if not isinstance(data, dict):
        raise Bad("reply must be a JSON object")
    for k in KEYS:
        if k not in data:
            raise Bad("missing key '%s'" % k)
    extra = [k for k in data if k not in KEYS]
    if extra:
        raise Bad("remove extra keys: %s" % ", ".join(extra))
    sal = text_field(data, "salutation", "salutation")
    gs = data["gift_summary"]
    if gs not in SUMMARIES:
        raise Bad("gift_summary must be exactly one of: %s" % "; ".join(SUMMARIES))
    dm = data["delivery_method"]
    if dm not in METHODS:
        raise Bad("delivery_method must be mail or email")
    sd = data["send_date"]
    if not isinstance(sd, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", sd):
        raise Bad("send_date must be the gift date as YYYY-MM-DD")
    try:
        d = date.fromisoformat(sd)
    except Exception:
        raise Bad("send_date is not a real date; copy the gift date as YYYY-MM-DD")
    sig = data["signature"]
    if not isinstance(sig, dict):
        raise Bad("signature must be an object with name and title")
    extra = [k for k in sig if k not in ("name", "title")]
    if extra:
        raise Bad("signature has extra keys: %s" % ", ".join(extra))
    name = text_field(sig, "name", "signature.name")
    title = text_field(sig, "title", "signature.title")
    out = {
        "salutation": sal,
        "gift_summary": gs,
        "send_date": (d + timedelta(days=7)).isoformat(),
        "delivery_method": dm,
        "signature": {"name": name, "title": title},
    }
    return out


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = build(parse(text))
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except SystemExit:
        print("FIX: run with --input <file>")
        return 1
    except Exception as e:
        print("FIX: could not process the reply (%s); output one valid JSON object" % type(e).__name__)
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one valid JSON object")
        code = 1
    sys.exit(1 if code else 0)
