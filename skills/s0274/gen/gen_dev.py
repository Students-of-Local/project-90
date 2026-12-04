#!/usr/bin/env python3
"""Development case generator for family s0274.

Prints N JSON rows per sample_no. Deterministic given --seed and --per-task.
"""
import argparse
import hashlib
import json
import sys

FAMILY_SAMPLE_NOS = [274]
TASK_ID = "8957"
GROUP_NAMES = {"Coastal": "CST", "Inland": "INL", "Highland": "HLD"}
GROUPS = ["Coastal", "Inland", "Highland"]
SURNAMES = ["Okafor", "Lindqvist", "Marchetti", "Ruiz", "Tanaka", "Brennan", "Haddad", "Novak"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, style):
    if style % 2 == 0 and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def build_case(seed, sample_no, idx):
    n = idx
    missing = pick([-99, 999, -1, 9999], seed, n, "miss")
    rmin = pick([10, 100, 20], seed, n, "min")
    rmax = rmin + pick([200, 800, 400], seed, n, "max")
    unit = pick([0.5, 2.0, 2.5, 1.5], seed, n, "unit")
    weights = {
        "coastal": pick([0.9, 1.2, 1.1], seed, n, "wc"),
        "inland": pick([0.8, 1.0, 1.3], seed, n, "wi"),
        "highland": pick([1.5, 2.0, 1.7], seed, n, "wh"),
    }
    nrec = 4 + h(seed, n, "nrec") % 5
    records = []
    for k in range(nrec):
        gi = h(seed, n, f"g{k}") % 3
        group = GROUPS[gi]
        rid = f"HH-{(n * 10 + k) % 900 + 100}"
        choice = h(seed, n, f"c{k}") % 6
        if choice == 0:
            raw = missing
        elif choice == 1:
            raw = rmax + 50 + k
        elif choice == 2:
            raw = rmin - 5 if rmin > 5 else rmin
        else:
            raw = rmin + (h(seed, n, f"v{k}") % (rmax - rmin))
        if k == 2 and records:
            rid = records[0]["id"]
        records.append({"id": rid, "group": group, "raw_value": raw})

    style = h(seed, n, "style")
    lines = [f"Survey codebook: missing code {missing}; valid range {fmt_num(rmin, style)} to {fmt_num(rmax, style)}; unit factor {unit}."]
    lines.append(f"Stratum weights: coastal {weights['coastal']}, inland {weights['inland']}, highland {weights['highland']}.")
    lines.append("Raw data file (id | stratum | raw value):")
    for r in records:
        code = GROUP_NAMES[r["group"]]
        lines.append(f"{r['id']} | {code} | {fmt_num(r['raw_value'], style + 1)}")
    text = "\n".join(lines)

    facts = {
        "missing_code": missing,
        "range_min": rmin,
        "range_max": rmax,
        "unit_factor": unit,
        "weights": weights,
        "records": records,
    }
    return {
        "id": f"d-s{seed}-t{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for sample_no in FAMILY_SAMPLE_NOS:
        for i in range(args.per_task):
            row = build_case(args.seed, sample_no, i)
            sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
