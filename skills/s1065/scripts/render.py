from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys

NUM_FIELDS = ["hourly_rate", "sheet_hours", "chart_hours", "computed_hours", "computed_rate"]


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse(text):
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    a = t.find("{")
    b = t.rfind("}")
    if a >= 0 and b > a:
        try:
            return json.loads(t[a:b + 1])
        except Exception:
            pass
    return None


def clean(x):
    x = round(x + 0.0, 2)
    if x == 0:
        x = 0.0
    return x


def num(v):
    if isinstance(v, str):
        s = v.strip().replace("$", "").replace(",", "")
        s = re.sub(r"\s*(hours|hrs|hr|h)(/hr)?$", "", s, flags=re.I).strip()
        try:
            v = float(s)
        except Exception:
            return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if not math.isfinite(v):
        return None
    return float(v)


def build(d):
    if not isinstance(d, dict):
        fail("reply must be one JSON object with employee, period_start, period_end, hourly_rate, sheet_hours, chart_hours, computed_hours, computed_rate.")
    emp = d.get("employee")
    if not isinstance(emp, str) or not emp.strip():
        fail("employee must be the employee name copied exactly as a non-empty string.")
    dates = {}
    for k in ("period_start", "period_end"):
        v = d.get(k)
        if not isinstance(v, str):
            fail(k + " must be a date string YYYY-MM-DD.")
        try:
            datetime.date.fromisoformat(v.strip())
        except Exception:
            fail(k + " must be a valid date written YYYY-MM-DD.")
        dates[k] = v.strip()
    n = {}
    for k in NUM_FIELDS:
        v = num(d.get(k))
        if v is None:
            fail(k + " must be a plain JSON number (no $ sign, no commas).")
        n[k] = v
    rate = n["hourly_rate"]
    sheet = n["sheet_hours"]
    chart = n["chart_hours"]
    ch = n["computed_hours"]
    cr = n["computed_rate"]
    out = []
    if sheet != chart:
        out.append({"source": "time_sheet", "kind": "hours_mismatch", "reported": sheet,
                    "expected": chart, "reconciled_amount": clean((chart - sheet) * rate)})
    if ch != sheet:
        out.append({"source": "wage_computation", "kind": "hours_mismatch", "reported": ch,
                    "expected": sheet, "reconciled_amount": clean((sheet - ch) * rate)})
    if cr != rate:
        out.append({"source": "wage_computation", "kind": "rate_mismatch", "reported": cr,
                    "expected": rate, "reconciled_amount": clean((rate - cr) * ch)})
    total = clean(sum(x["reconciled_amount"] for x in out))
    return {"employee": emp.strip(), "period_start": dates["period_start"],
            "period_end": dates["period_end"],
            "hourly_rate": rate, "sheet_hours": sheet, "chart_hours": chart,
            "computed_hours": ch, "computed_rate": cr,
            "discrepancies": out,
            "total_reconciled_amount": total}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        if not text.strip():
            fail("reply was empty; output the JSON object with the extracted facts.")
        d = parse(text)
        if d is None:
            fail("reply is not valid JSON; output one JSON object only.")
        res = build(d)
        print(json.dumps(res))
        sys.exit(0)
    except SystemExit:
        raise
    except BaseException as e:
        print("FIX: could not process reply (" + type(e).__name__ + "); output one valid JSON object with the required fields.")
        sys.exit(1)


if __name__ == "__main__":
    main()
