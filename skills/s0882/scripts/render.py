from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

FEES = {
    "fishing": {"annual": ("25.00", "55.00"), "three_day": ("11.50", "18.50")},
    "small_game": {"annual": ("20.00", "85.00"), "three_day": ("9.00", "30.00")},
    "deer_permit": {"annual": ("35.00", "210.00"), "three_day": ("17.50", "75.00")},
}
CENT = Decimal("0.01")


class Fix(Exception):
    pass


def parse_reply(text):
    text = (text or "").strip()
    if not text:
        raise Fix("the reply is empty; answer with one JSON object with the 10 keys.")
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text).strip()
    try:
        obj = json.loads(text)
    except Exception:
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a:
            raise Fix("the reply is not valid JSON; answer with one JSON object only.")
        try:
            obj = json.loads(text[a:b + 1])
        except Exception:
            raise Fix("the reply is not valid JSON; answer with one JSON object only.")
    if not isinstance(obj, dict):
        raise Fix("the reply must be a JSON object with the 10 keys.")
    return obj


def need(obj, key):
    if key not in obj or obj[key] is None:
        raise Fix("missing key '%s'; add it to the reply." % key)
    return obj[key]


def to_dec(v, key):
    if isinstance(v, bool):
        raise Fix("'%s' must be a number." % key)
    if isinstance(v, (int, float)):
        s = str(v)
    elif isinstance(v, str):
        s = v.replace("$", "").replace(",", "").strip()
    else:
        raise Fix("'%s' must be a number." % key)
    try:
        d = Decimal(s)
    except (InvalidOperation, ValueError):
        raise Fix("'%s' must be a plain number without symbols." % key)
    if not d.is_finite() or d < 0:
        raise Fix("'%s' must be a number of 0 or more." % key)
    return d


def to_int(v, key):
    d = to_dec(v, key)
    if d != d.to_integral_value():
        raise Fix("'%s' must be a whole number." % key)
    return int(d)


def to_enum(v, key, allowed, aliases=None):
    if not isinstance(v, str):
        raise Fix("'%s' must be one of %s." % (key, ", ".join(allowed)))
    s = v.strip().lower().replace(" ", "_").replace("-", "_")
    if aliases and s in aliases:
        s = aliases[s]
    if s not in allowed:
        raise Fix("'%s' must be one of %s." % (key, ", ".join(allowed)))
    return s


def to_text(v, key):
    if not isinstance(v, str) or not v.strip():
        raise Fix("'%s' must be a non-empty string copied from the packet." % key)
    return v.strip()


def money(d):
    return float(d.quantize(CENT, rounding=ROUND_HALF_UP))


def compute(obj):
    name = to_text(need(obj, "holder_name"), "holder_name")
    serial = to_text(need(obj, "document_number"), "document_number")
    ds = to_text(need(obj, "application_date"), "application_date")
    try:
        d0 = date.fromisoformat(ds)
    except Exception:
        raise Fix("'application_date' must be a real date written YYYY-MM-DD.")
    age = to_int(need(obj, "age_years"), "age_years")
    months = to_int(need(obj, "residence_months"), "residence_months")
    kind = to_enum(need(obj, "license_kind"), "license_kind",
                   ["fishing", "small_game", "deer_permit"])
    term = to_enum(need(obj, "term"), "term", ["annual", "three_day"],
                   {"3_day": "three_day"})
    card = to_enum(need(obj, "hunter_ed_card"), "hunter_ed_card", ["yes", "no"])
    rev = to_enum(need(obj, "revocation_status"), "revocation_status",
                  ["clear", "revoked"])
    paid = to_dec(need(obj, "amount_tendered"), "amount_tendered")

    resident = months >= 6
    base = Decimal(FEES[kind][term][0 if resident else 1])
    if resident and age >= 65:
        base = base / 2
    fee = base + Decimal("2.00")

    hunting = kind != "fishing"
    if rev == "revoked":
        decision = "deny_revoked"
    elif not hunting and age < 16:
        decision = "not_required"
    elif hunting and age < 12:
        decision = "deny_age"
    elif hunting and age < 40 and card == "no":
        decision = "deny_hunter_ed"
    elif paid < fee:
        decision = "hold_short_payment"
    else:
        decision = "issue"

    if decision in ("issue", "hold_short_payment"):
        fee_due = fee
    else:
        fee_due = Decimal("0")
    change = paid - fee if decision == "issue" else paid

    if term == "annual":
        exp = date(d0.year, 12, 31)
    else:
        exp = d0 + timedelta(days=2)

    return {
        "holder_name": name,
        "document_number": serial,
        "document_type": ("resident_" if resident else "nonresident_") + kind,
        "decision": decision,
        "fee_due": money(fee_due),
        "change_due": money(change),
        "expiration_date": exp.isoformat(),
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, "r", encoding="utf-8") as fh:
            text = fh.read()
        out = compute(parse_reply(text))
        print(json.dumps(out))
        return 0
    except Fix as e:
        print("FIX: " + str(e))
        return 1
    except SystemExit:
        print("FIX: run with --input <file>.")
        return 1
    except Exception as e:
        print("FIX: could not process the reply (%s); answer with one JSON object with the 10 keys." % type(e).__name__)
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; answer with one JSON object with the 10 keys.")
        code = 1
    sys.exit(0 if code == 0 else 1)
