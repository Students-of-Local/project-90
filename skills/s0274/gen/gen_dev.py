import argparse
import hashlib
import json
import sys

NAMES = ["north", "south", "east"]
CUE = {"north": "North", "south": "South", "east": "East"}


def h(seed, n):
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def fmt_num(x, comma):
    if isinstance(x, float):
        s = ("%.2f" % x).rstrip("0").rstrip(".")
        return s
    if comma and abs(x) >= 1000:
        return f"{x:,}"
    return str(x)


def build_case(seed, n, idx):
    k = h(seed, n)
    valid_min = [10, 0, 5, 1][k % 4]
    valid_max = [200, 60.5, 150, 99][(k >> 3) % 4]
    missing = [-999, -1, -9, 0][(k >> 6) % 4]
    if missing >= valid_min and missing <= valid_max:
        missing = -999
    factor = [1.1, 0.85, 1.25, 0.9][(k >> 9) % 4]
    pops = {
        "north": 1000 + (k >> 12) % 3000,
        "south": 800 + (k >> 15) % 2500,
        "east": 500 + (k >> 18) % 1500,
    }
    nrec = 5 + (k >> 21) % 5
    records = []
    for i in range(nrec):
        ki = h(seed, f"{n}-r{i}")
        g = NAMES[ki % 3]
        kind = (ki >> 4) % 6
        if kind == 0:
            val = missing
        elif kind == 1:
            val = valid_max + 1 + (ki >> 8) % 50
        elif kind == 2 and i > 0:
            rid_prev = records[(ki >> 10) % len(records)]["record_id"]
        else:
            val = valid_min + ((ki >> 12) % int((valid_max - valid_min) * 10 + 1)) / 10.0
            val = round(val, 1)
        rid = f"R{seed}{n:02d}-{i + 1:02d}"
        if kind == 2 and i > 0:
            rid = rid_prev
            val = valid_min + 3
        records.append({"record_id": rid, "group": g, "value": val})
    return {
        "valid_min": valid_min,
        "valid_max": valid_max,
        "missing_code": missing,
        "adjustment_factor": factor,
        "populations": pops,
        "records": records,
    }


def render(facts, seed, n):
    comma = (h(seed, n) >> 30) % 2 == 0
    lines = []
    lines.append(f"Codebook for survey wave {seed}-{n}.")
    lines.append("Valid range for the measured variable: from %s to %s inclusive." % (
        fmt_num(facts["valid_min"], comma), fmt_num(facts["valid_max"], comma)))
    lines.append(f"Missing value code: {facts['missing_code']}.")
    lines.append(f"Adjustment factor applied to valid values: {facts['adjustment_factor']}.")
    p = facts["populations"]
    lines.append("Regional population totals (frame table):")
    for g in NAMES:
        lines.append(f"  {CUE[g]} population {fmt_num(p[g], comma)}")
    lines.append("Raw data file (record id, region, value):")
    for r in facts["records"]:
        lines.append(f"  {r['record_id']} | {CUE[r['group']]} | {fmt_num(r['value'], False)}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(1, args.per_task + 1):
        facts = build_case(args.seed, n, n)
        inp = render(facts, args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t274-{n:02d}",
            "sample_no": 274,
            "input": inp,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
