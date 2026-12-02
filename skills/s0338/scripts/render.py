import argparse
import json
import re
import sys

FIELDS = ["planned_value", "earned_value", "actual_cost", "budget_at_completion"]


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse(text):
    t = text.strip()
    if not t:
        fail("empty reply; output a JSON object with project_name, planned_value, earned_value, actual_cost, budget_at_completion.")
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        obj = json.loads(t)
    except Exception:
        a = t.find("{")
        b = t.rfind("}")
        obj = None
        if a != -1 and b > a:
            try:
                obj = json.loads(t[a:b + 1])
            except Exception:
                obj = None
        if obj is None:
            fail("reply is not valid JSON; output only one JSON object with the five fields.")
    if not isinstance(obj, dict):
        fail("reply must be a JSON object with the five fields.")
    return obj


def num(obj, key):
    if key not in obj:
        fail("missing field %s; include it as a plain number." % key)
    v = obj[key]
    if isinstance(v, bool):
        fail("%s must be a number." % key)
    if isinstance(v, str):
        s = re.sub(r"[\$,\s]", "", v)
        try:
            v = float(s)
        except Exception:
            fail("%s must be a plain number like 12345." % key)
    if not isinstance(v, (int, float)):
        fail("%s must be a number." % key)
    v = float(v)
    if v != v or v in (float("inf"), float("-inf")):
        fail("%s must be a finite number." % key)
    return v


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        obj = parse(text)
        name = obj.get("project_name")
        if not isinstance(name, str) or not name.strip():
            fail("project_name must be a non-empty string copied from the input.")
        name = name.strip()
        pv, ev, ac, bac = [num(obj, k) for k in FIELDS]
        if ac == 0:
            fail("actual_cost is 0; re-read the input and copy the actual cost (AC).")
        if pv == 0:
            fail("planned_value is 0; re-read the input and copy the planned value (PV).")
        cv = round(ev - ac, 2)
        sv = round(ev - pv, 2)
        cpi = round(ev / ac, 2)
        spi = round(ev / pv, 2)
        if cpi == 0:
            fail("earned_value gives CPI 0; re-read the input and copy the earned value (EV).")
        eac = round(bac / cpi, 2)
        cs = "under_budget" if cv > 0 else ("on_budget" if cv == 0 else "over_budget")
        ss = "ahead_of_schedule" if sv > 0 else ("on_schedule" if sv == 0 else "behind_schedule")
        out = {
            "project_name": name,
            "planned_value": pv,
            "earned_value": ev,
            "actual_cost": ac,
            "budget_at_completion": bac,
            "cost_variance": cv,
            "schedule_variance": sv,
            "cost_performance_index": cpi,
            "schedule_performance_index": spi,
            "estimate_at_completion": eac,
            "cost_status": cs,
            "schedule_status": ss,
        }
        print(json.dumps(out))
        sys.exit(0)
    except SystemExit:
        raise
    except BaseException as e:
        print("FIX: could not process reply (%s); output only the JSON object with the five fields." % type(e).__name__)
        sys.exit(1)


if __name__ == "__main__":
    main()
