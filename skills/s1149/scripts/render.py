from __future__ import annotations

import json
import re
import sys
from decimal import Decimal, InvalidOperation


class Fix(Exception):
    pass


def to_dec(value, label):
    if isinstance(value, bool):
        raise Fix(f"{label} must be a plain number such as 5120")
    if isinstance(value, (int, float)):
        try:
            return Decimal(str(value))
        except InvalidOperation:
            raise Fix(f"{label} must be a plain number such as 5120")
    if isinstance(value, str):
        s = value.strip().replace("$", "").replace(",", "").replace(" ", "")
        try:
            return Decimal(s)
        except InvalidOperation:
            raise Fix(f"{label} must be a plain number such as 5120")
    raise Fix(f"{label} must be a plain number such as 5120")


def parse(text):
    t = text.strip()
    if not t:
        raise Fix("the reply is empty; reply with one JSON object with a drawers list")
    m = re.match(r"^```[a-zA-Z]*\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    try:
        return json.loads(t)
    except Exception:
        raise Fix("the reply is not valid JSON; reply with one JSON object only")


def fnum(d):
    return float(round(d, 2))


def build(data):
    if not isinstance(data, dict):
        raise Fix("the reply must be a JSON object with a drawers list")
    drawers = data.get("drawers")
    if not isinstance(drawers, list) or not drawers:
        raise Fix("add a non-empty drawers list: each item has drawer, assigned, counted, status")
    out = []
    total = Decimal(0)
    for i, d in enumerate(drawers):
        if not isinstance(d, dict):
            raise Fix(f"drawers[{i}] must be an object with drawer, assigned, counted, status")
        name = d.get("drawer")
        if not isinstance(name, str) or not name.strip():
            raise Fix(f"drawers[{i}].drawer must be the drawer name copied exactly, e.g. Drawer 3")
        if "assigned" not in d or "counted" not in d:
            raise Fix(f"drawers[{i}] ({name}) needs both assigned and counted numbers")
        a = to_dec(d["assigned"], f"drawers[{i}].assigned")
        c = to_dec(d["counted"], f"drawers[{i}].counted")
        dep = c - a
        # status is derived from the numbers; the student's label is not trusted
        if c == a:
            want = "balanced"
        elif c > a:
            want = "over"
        else:
            want = "short"
        total += dep
        out.append({
            "drawer": name,
            "assigned": fnum(a),
            "counted": fnum(c),
            "deposit": fnum(dep),
            "status": want,
        })
    return {"deposit_total": fnum(total), "drawers": out}


def main():
    try:
        argv = sys.argv[1:]
        path = None
        for i, a in enumerate(argv):
            if a == "--input" and i + 1 < len(argv):
                path = argv[i + 1]
            elif a.startswith("--input="):
                path = a.split("=", 1)[1]
        if path is None:
            raise Fix("no input file was given")
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except Exception:
            raise Fix("could not read the reply file")
        result = build(parse(text))
        sys.stdout.write(json.dumps(result) + "\n")
        return 0
    except Fix as e:
        print(f"FIX: {e}")
        return 1
    except Exception:
        print("FIX: the reply could not be processed; reply with one JSON object with a drawers list")
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: the reply could not be processed")
        code = 1
    sys.exit(1 if code else 0)
