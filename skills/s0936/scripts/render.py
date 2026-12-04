import argparse
import json
import re
import sys
from decimal import Decimal


class Fix(Exception):
    pass


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def parse(text):
    text = text.strip()
    if not text:
        raise Fix("the reply is empty; output the JSON object described in SKILL.md")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        raise Fix("the reply is not valid JSON; output only one JSON object")


def build(data):
    if not isinstance(data, dict):
        raise Fix("the reply must be a JSON object")
    for k in ("worker", "shift_hours", "overtime_threshold", "items"):
        if k not in data:
            raise Fix("missing field '%s'; include every field from the output format" % k)
    worker = data["worker"]
    if not isinstance(worker, str) or not worker.strip():
        raise Fix("worker must be the worker name as a string")
    hours = data["shift_hours"]
    if not isinstance(hours, list) or not hours or not all(is_num(h) for h in hours):
        raise Fix("shift_hours must be a non-empty list of numbers, one per shift")
    thr = data["overtime_threshold"]
    if not is_num(thr):
        raise Fix("overtime_threshold must be a number")
    items = data["items"]
    if not isinstance(items, list):
        raise Fix("items must be a list")
    out_items = []
    for it in items:
        if not isinstance(it, dict):
            raise Fix("each entry of items must be an object")
        name = it.get("item")
        oh = it.get("on_hand")
        mn = it.get("minimum")
        if not isinstance(name, str) or not name:
            raise Fix("each item needs 'item' as the exact name string")
        if not is_int(oh):
            raise Fix("on_hand of '%s' must be an integer (the counted number)" % name)
        if not is_int(mn):
            raise Fix("minimum of '%s' must be an integer (the reorder minimum)" % name)
        if oh == 0:
            st = "missing"
        elif oh < mn:
            st = "low"
        else:
            st = "ok"
        out_items.append({"item": name, "on_hand": oh, "status": st})
    total = sum((Decimal(str(h)) for h in hours), Decimal(0))
    ot = total - Decimal(str(thr))
    if ot < 0:
        ot = Decimal(0)
    return {
        "worker": worker,
        "total_hours": float(total),
        "overtime_hours": float(ot),
        "items": out_items,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    try:
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        result = build(parse(text))
    except Fix as e:
        print("FIX: " + str(e))
        return 1
    except Exception as e:
        print("FIX: could not process the reply (%s); output one valid JSON object" % type(e).__name__)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except SystemExit:
        code = 1
    except BaseException:
        print("FIX: could not process the reply; output one valid JSON object")
        code = 1
    sys.exit(1 if code else 0)
