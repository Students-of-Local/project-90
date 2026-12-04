from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation

NOT_RESERVE = re.compile(
    r"cash flow|capital expenditure|receipts|payroll|net operating|covenant|wait\b|let's|need to|not a reserve",
    re.IGNORECASE,
)


class Bad(Exception):
    pass


def num(v, label):
    if isinstance(v, bool):
        raise Bad("%s must be a plain number, not true/false" % label)
    if isinstance(v, (int, float)):
        d = Decimal(str(v))
    elif isinstance(v, str):
        s = v.replace(",", "").replace("$", "").strip()
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise Bad("%s must be a number with digits only (no commas)" % label)
    else:
        raise Bad("%s must be a number" % label)
    if not d.is_finite():
        raise Bad("%s must be a finite number" % label)
    return d


def text(v, label):
    if not isinstance(v, str) or not v.strip():
        raise Bad("%s must be a non-empty string copied from the packet" % label)
    return v.strip()


def looks_like_junk(name):
    if len(name) > 60:
        return True
    if any(c in name for c in ":?;[]{}"):
        return True
    if NOT_RESERVE.search(name):
        return True
    return False


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read().strip()
    if not raw:
        raise Bad("reply is empty; output the JSON object described in SKILL.md")
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", raw, re.DOTALL)
    if m:
        raw = m.group(1)
    try:
        data = json.loads(raw)
    except Exception:
        raise Bad("reply is not valid JSON; output one JSON object and nothing else")
    if not isinstance(data, dict):
        raise Bad("reply must be a JSON object")
    return data


def compute(data):
    for k in ("entity", "period", "reserve_checks", "net_operating", "compliance_floor"):
        if k not in data:
            raise Bad("missing key '%s'; include every key from the reply shape" % k)
    entity = text(data["entity"], "entity")
    period = text(data["period"], "period")
    rc = data["reserve_checks"]
    if not isinstance(rc, list) or not rc:
        raise Bad("reserve_checks must be a non-empty list of reserves")
    seen = set()
    checks = []
    any_below = False
    for i, item in enumerate(rc):
        if not isinstance(item, dict):
            raise Bad("reserve_checks[%d] must be an object" % i)
        raw_name = item.get("name")
        if isinstance(raw_name, str) and looks_like_junk(raw_name.strip()):
            continue  # not a reserve fund (comment or cash-flow line)
        if item.get("balance") is None or item.get("required_minimum") is None:
            continue  # no figures: not a real reserve entry
        name = text(item.get("name"), "reserve_checks[%d].name" % i)
        bal = num(item["balance"], "reserve_checks[%d].balance" % i)
        mn = num(item["required_minimum"], "reserve_checks[%d].required_minimum" % i)
        if bal < mn:
            status = "below"
        elif bal == mn:
            status = "meets"
        else:
            status = "exceeds"
        if name in seen:
            continue
        seen.add(name)
        if status == "below":
            any_below = True
        checks.append({"name": name, "status": status})
    if not checks:
        raise Bad("no reserve funds found; list each reserve from the reserve schedule with name, balance, required_minimum, status")
    net = num(data["net_operating"], "net_operating")
    floor = num(data["compliance_floor"], "compliance_floor")
    cf = net >= floor
    return {
        "entity": entity,
        "period": period,
        "reserve_checks": checks,
        "cash_flow_compliant": cf,
        "all_requirements_met": bool(cf and not any_below),
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
    except SystemExit:
        print("FIX: render.py needs --input <file>")
        return 1
    except Exception:
        print("FIX: bad arguments")
        return 1
    try:
        data = load(args.input)
        out = compute(data)
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except Bad as e:
        print("FIX: " + str(e))
        return 1
    except Exception:
        print("FIX: reply could not be processed; output one JSON object exactly as in the reply shape")
        return 1


if __name__ == "__main__":
    sys.exit(main())
