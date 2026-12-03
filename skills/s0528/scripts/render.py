from __future__ import annotations

import argparse
import json
import re
import sys

SUMMARY = "Group means were compared on the outcome measure."


class Bad(Exception):
    pass


def parse(text):
    t = text.strip()
    if not t:
        raise Bad("the reply is empty; reply with one JSON object with title, table, fact_sheet, report_summary")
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
    raise Bad("the reply is not valid JSON; reply with only one JSON object")


def isint(v):
    return isinstance(v, int) and not isinstance(v, bool)


def isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def build(data):
    if not isinstance(data, dict):
        raise Bad("the reply must be a JSON object")
    for k in ("title", "table", "fact_sheet", "report_summary"):
        if k not in data:
            raise Bad("missing key '%s'" % k)
    title = data["title"]
    if not isinstance(title, str) or not title.strip():
        raise Bad("'title' must be the non-empty study title string")
    table = data["table"]
    if not isinstance(table, list) or not table:
        raise Bad("'table' must be a non-empty list of {group, n, mean} rows")
    rows = []
    total = 0
    for i, r in enumerate(table):
        if not isinstance(r, dict):
            raise Bad("table row %d must be an object with group, n, mean" % i)
        g, n, mean = r.get("group"), r.get("n"), r.get("mean")
        if not isinstance(g, str) or not g:
            raise Bad("table row %d: 'group' must be a string copied from the input" % i)
        if not isint(n):
            raise Bad("table row %d: 'n' must be an integer without quotes or commas" % i)
        if not isnum(mean):
            raise Bad("table row %d: 'mean' must be a number" % i)
        rows.append({"group": g, "n": n, "mean": mean})
        total += n
    fs = data["fact_sheet"]
    if not isinstance(fs, dict):
        raise Bad("'fact_sheet' must be an object with sample_size, highest_group, finding")
    hg = fs.get("highest_group")
    if not isinstance(hg, str) or not hg:
        raise Bad("fact_sheet.highest_group must be the group name with the largest mean")
    fin = fs.get("finding")
    if fin not in ("difference_found", "no_difference"):
        raise Bad("fact_sheet.finding must be 'difference_found' or 'no_difference'")
    means = [r["mean"] for r in rows]
    top = max(means)
    tops = [r["group"] for r in rows if r["mean"] == top]
    if hg not in [r["group"] for r in rows]:
        raise Bad("fact_sheet.highest_group must be exactly one of the table group names; the group with the largest mean (%s) is: %s" % (top, tops[0]))
    if hg not in tops:
        raise Bad("fact_sheet.highest_group is wrong: the largest mean is %s, which belongs to: %s" % (top, tops[0]))
    same = all(m == means[0] for m in means)
    if same and fin != "no_difference":
        raise Bad("fact_sheet.finding must be 'no_difference' because all means are exactly equal")
    if not same and fin != "difference_found":
        raise Bad("fact_sheet.finding must be 'difference_found' because the means are not all equal (ignore the reviewer note wording)")
    if data["report_summary"] != SUMMARY:
        raise Bad("report_summary must be exactly: " + SUMMARY)
    return {
        "title": title,
        "table": rows,
        "fact_sheet": {"sample_size": total, "highest_group": hg, "finding": fin},
        "report_summary": SUMMARY,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        out = build(parse(text))
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except Bad as e:
        print("FIX: " + str(e))
        return 1
    except BaseException as e:
        print("FIX: could not process the reply (%s); reply with one valid JSON object" % type(e).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
