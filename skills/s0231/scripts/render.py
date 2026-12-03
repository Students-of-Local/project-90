#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation


class Bad(Exception):
    pass


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except Exception as e:
        raise Bad("cannot read the reply file: %s" % e)
    text = text.strip()
    if not text:
        raise Bad("the reply is empty; output one JSON object with the required keys")
    m = re.match(r"^```[a-zA-Z]*\s*(.*?)\s*```$", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except Exception:
        raise Bad("the reply is not valid JSON; output only one JSON object")
    if not isinstance(obj, dict):
        raise Bad("the reply must be a JSON object")
    return obj


def text_field(obj, key, strip_word=None):
    if key not in obj:
        raise Bad("missing key '%s'" % key)
    v = obj[key]
    if isinstance(v, bool) or v is None:
        raise Bad("'%s' must be a string" % key)
    if isinstance(v, (int, float)):
        v = str(v)
    if not isinstance(v, str):
        raise Bad("'%s' must be a string" % key)
    v = v.strip()
    if strip_word:
        v2 = re.sub(r"^" + strip_word + r"\b(?:\s*no\.)?[\s.#:]*", "", v, flags=re.I).strip()
        if v2:
            v = v2
    v = v.rstrip(",.;:").strip()
    if not v:
        raise Bad("'%s' must not be empty" % key)
    return v


def num_field(obj, key):
    if key not in obj:
        raise Bad("missing key '%s'" % key)
    v = obj[key]
    if isinstance(v, bool) or v is None:
        raise Bad("'%s' must be a number" % key)
    s = str(v).strip().replace(",", "")
    try:
        d = Decimal(s)
    except (InvalidOperation, ValueError):
        m = re.search(r"-?\d+(?:\.\d+)?", s)
        if not m:
            raise Bad("'%s' must be a number without units" % key)
        try:
            d = Decimal(m.group(0))
        except (InvalidOperation, ValueError):
            raise Bad("'%s' must be a number without units" % key)
    if not d.is_finite():
        raise Bad("'%s' must be a finite number" % key)
    return d


def norm(s):
    return re.sub(r"\s+", "", s).casefold()


def build(obj):
    pid = text_field(obj, "parcel_id")
    rl = text_field(obj, "record_lot", "lot")
    cl = text_field(obj, "cert_lot", "lot")
    rb = text_field(obj, "record_block", "block")
    cb = text_field(obj, "cert_block", "block")
    ra = num_field(obj, "record_acres")
    ca = num_field(obj, "cert_acres")
    d = []
    if norm(rl) != norm(cl):
        d.append("lot_mismatch")
    if norm(rb) != norm(cb):
        d.append("block_mismatch")
    if ra != ca:
        d.append("acreage_mismatch")
    matches = "no" if d else "yes"
    if not d:
        d = ["none"]
    return {"matches": matches, "parcel_id": pid, "discrepancies": d}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        out = build(load(args.input))
        print(json.dumps(out))
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except SystemExit:
        print("FIX: call with --input <file>")
        return 1
    except Exception as e:
        print("FIX: could not process the reply (%s); output one JSON object with the required keys" % type(e).__name__)
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one JSON object with the required keys")
        code = 1
    sys.exit(1 if code else 0)
