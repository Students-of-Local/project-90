from __future__ import annotations

import json
import re
import sys
from fractions import Fraction
from pathlib import Path


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def num(d, key, integer=False):
    if key not in d:
        fail("missing key '%s' in the JSON reply" % key)
    v = d[key]
    if isinstance(v, bool):
        fail("'%s' must be a number" % key)
    if isinstance(v, str):
        s = v.strip().replace(",", "").rstrip("%").strip()
        try:
            f = Fraction(s)
        except Exception:
            fail("'%s' must be a number, got %r" % (key, v))
    elif isinstance(v, (int, float)):
        try:
            f = Fraction(str(v))
        except Exception:
            fail("'%s' must be a finite number" % key)
    else:
        fail("'%s' must be a number" % key)
    if f < 0:
        fail("'%s' must not be negative" % key)
    if integer and f.denominator != 1:
        fail("'%s' must be a whole number" % key)
    return f


def clean_name(seg):
    s = seg.strip()
    s2 = re.sub(r"[\s,:;.\-]*capacity\s+review[\s.]*$", "", s, flags=re.I).strip()
    return s2 if s2 else s


def run(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except Exception:
        fail("could not read the reply file")
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    if not text:
        fail("empty reply; output one JSON object with segment, current_units, demand_units, target_utilization_percent, growth_headroom_percent")
    try:
        d = json.loads(text)
    except Exception:
        fail("reply is not valid JSON; output one JSON object only")
    if not isinstance(d, dict):
        fail("reply must be a JSON object")
    seg = d.get("segment")
    if not isinstance(seg, str) or not seg.strip():
        fail("'segment' must be the non-empty segment name string copied exactly")
    seg = clean_name(seg)
    cur = num(d, "current_units", True)
    dem = num(d, "demand_units", True)
    tgt = num(d, "target_utilization_percent")
    hr = num(d, "growth_headroom_percent")
    if tgt <= 0:
        fail("'target_utilization_percent' must be greater than 0 (write it as a percent, e.g. 60.0)")
    req_f = dem * (100 + hr) / tgt
    req = -((-req_f.numerator) // req_f.denominator)
    cur_i = int(cur)
    if req > cur_i:
        action = "grow"
    elif req < cur_i:
        action = "shrink"
    else:
        action = "keep"
    out = {"segment": seg, "required_units": int(req), "current_units": cur_i, "action": action}
    print(json.dumps(out))
    sys.exit(0)


def main():
    try:
        args = sys.argv[1:]
        if "--input" not in args or args.index("--input") + 1 >= len(args):
            fail("usage: render.py --input <file>")
        run(args[args.index("--input") + 1])
    except SystemExit:
        raise
    except BaseException:
        fail("could not process the reply; output one valid JSON object with the required keys")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        sys.exit(0 if code == 0 else 1)
