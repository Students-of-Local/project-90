from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

CATS = ("repair", "preventive_maintenance")


def fail(msg):
    print("FIX: " + msg)
    return 1


def parse(text):
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    return json.loads(t)


def num(x):
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def run(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except Exception as e:
        return fail("could not read reply: %s" % e)
    if not text.strip():
        return fail("empty reply; output a JSON object with site and breakdown.")
    try:
        data = parse(text)
    except Exception:
        return fail("reply is not valid JSON; output only {\"site\": ..., \"breakdown\": [{\"category\": ..., \"cost\": ...}]}.")
    if not isinstance(data, dict):
        return fail("reply must be a JSON object.")
    site = data.get("site")
    if not isinstance(site, str) or not site.strip():
        return fail("missing 'site': copy the site name from the input.")
    items = data.get("breakdown")
    if not isinstance(items, list) or not items:
        return fail("'breakdown' must be a non-empty list with one entry per line item.")
    sums = {c: Decimal(0) for c in CATS}
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            return fail("breakdown entry %d must be an object with category and cost." % i)
        c = it.get("category")
        if c not in CATS:
            return fail("breakdown entry %d: category must be 'repair' or 'preventive_maintenance'." % i)
        v = it.get("cost")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v < 0:
            return fail("breakdown entry %d: cost must be a plain non-negative number (no $ or commas)." % i)
        sums[c] += Decimal(str(v))
    total = sums[CATS[0]] + sums[CATS[1]]
    out = {
        "site": site.strip(),
        "total_cost": num(total),
        "breakdown": [{"category": c, "cost": num(sums[c])} for c in CATS],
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
        return fail("bad invocation; need --input <file>.")
    except Exception as e:
        return fail("unexpected error: %s" % e)


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; resend the JSON reply.")
        code = 1
    sys.exit(1 if code else 0)
