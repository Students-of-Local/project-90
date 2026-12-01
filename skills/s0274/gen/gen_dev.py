#!/usr/bin/env python3
"""Development case generator for skill s0274."""
import argparse
import hashlib
import json
import sys

FAMILY = "s0274"
SAMPLE_NOS = [274]

NAMES = ["alpha", "bravo", "cedar", "delta", "ember", "fjord", "garnet", "harbor",
         "iris", "juniper", "kestrel", "lumen", "maple", "nimbus", "orchid", "prism"]


def h(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def pick(seed, n, k, mod):
    return h(seed, f"{n}-{k}")[0] % mod


def make_case(seed, sample_no, idx):
    key = f"{seed}-{sample_no}-{idx}"
    rng = lambda k, m: hashlib.sha256(f"{key}-{k}".encode()).digest()[0] % m
    count = 3 + rng("count", 5)
    records = []
    inaccuracies = []
    for i in range(count):
        name = NAMES[(rng(f"name{i}", len(NAMES)) + i) % len(NAMES)]
        rid = f"{name}-{idx}{i}"
        value = 10 + rng(f"v{i}", 90)
        weight = (1 + rng(f"w{i}", 9)) / 10.0
        if rng(f"bad{i}", 5) == 0:
            # inaccuracy: negative value flagged and zeroed
            value_raw = -value
            inaccuracies.append(f"{rid}: negative value {value_raw} set to 0")
            value = 0
        else:
            value_raw = value
        records.append({"id": rid, "value": value_raw, "weight": weight})
    organized = []
    total = 0.0
    for rec in records:
        v = rec["value"] if rec["value"] >= 0 else 0
        adjusted = round(v * 1.0, 2)
        organized.append({"id": rec["id"], "value": rec["value"],
                          "weight": rec["weight"], "adjusted": adjusted})
        total += adjusted * rec["weight"]
    weighted_total = round(total, 2)
    raw_input = {"records": records,
                 "instructions": "organize by id, flag negative values as inaccuracies, "
                                  "set them to 0, weighted_total = sum(adjusted*weight)"}
    expected = {"organized": organized, "inaccuracies": inaccuracies,
                "weighted_total": weighted_total}
    return raw_input, expected


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for sample_no in SAMPLE_NOS:
        for idx in range(args.per_task):
            inp, exp = make_case(args.seed, sample_no, idx)
            norm = json.dumps(inp, sort_keys=True).lower()
            if norm in seen:
                continue
            seen.add(norm)
            row = {"id": f"d-s{args.seed}-t{sample_no}-{idx:02d}",
                   "sample_no": sample_no, "input": inp, "expected": exp}
            out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
