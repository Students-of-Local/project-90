from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

ENDORSE = {
    "fire": "protective_safeguards",
    "flood": "flood_exclusion",
    "theft": "theft_deductible",
}


class Bad(Exception):
    pass


def load(text):
    text = text.strip()
    if not text:
        raise Bad("reply is empty. Reply with one JSON object.")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except Exception:
        i, j = text.find("{"), text.rfind("}")
        if i < 0 or j <= i:
            raise Bad("reply is not valid JSON. Reply with one JSON object only.")
        try:
            obj = json.loads(text[i:j + 1])
        except Exception:
            raise Bad("reply is not valid JSON. Reply with one JSON object only.")
    if not isinstance(obj, dict):
        raise Bad("reply must be a JSON object.")
    return obj


def money(obj, key):
    if key not in obj:
        raise Bad("missing key %s." % key)
    v = obj[key]
    if isinstance(v, bool):
        raise Bad("%s must be a number." % key)
    if isinstance(v, (int, float)):
        d = Decimal(str(v))
    elif isinstance(v, str):
        s = v.replace(",", "").replace("$", "").strip()
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise Bad("%s must be a number copied from the note." % key)
    else:
        raise Bad("%s must be a number." % key)
    if d < 0:
        raise Bad("%s must not be negative." % key)
    return d


def q(d, places):
    return d.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def build(obj):
    if "policy_number" not in obj:
        raise Bad("missing key policy_number.")
    pol = str(obj["policy_number"]).strip()
    if not re.fullmatch(r"POL-\d+", pol):
        raise Bad("policy_number must look like POL-12345.")
    limit = money(obj, "coverage_limit")
    prem = money(obj, "base_premium")
    rating = str(obj.get("risk_rating", "")).strip().lower()
    if rating not in ("acceptable", "marginal", "poor"):
        raise Bad("risk_rating must be acceptable, marginal or poor.")
    hazard = str(obj.get("hazard", "")).strip().lower()
    if hazard not in ENDORSE:
        raise Bad("hazard must be fire, flood or theft.")
    endorsement, applied = "none", "none"
    new_limit, new_prem = limit, prem
    if rating == "marginal":
        new_limit = limit * Decimal("0.90")
        endorsement = ENDORSE[hazard]
    elif rating == "poor":
        new_limit = limit * Decimal("0.75")
        new_prem = prem * Decimal("1.30")
        applied = "surcharge_30"
    return {
        "policy_number": pol,
        "risk_rating": rating,
        "new_coverage_limit": int(q(new_limit, "1")),
        "endorsement": endorsement,
        "rating_applied": applied,
        "new_premium": float(q(new_prem, "0.01")),
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = build(load(text))
        print(json.dumps(out))
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except BaseException as e:
        print("FIX: could not process the reply (%s). Reply with one JSON object with keys policy_number, coverage_limit, base_premium, risk_rating, hazard." % type(e).__name__)
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error. Reply with one JSON object.")
        code = 1
    sys.exit(1 if code else 0)
