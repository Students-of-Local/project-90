#!/usr/bin/env python3
"""Development case generator for family s0158.

Prints JSON lines with id, sample_no, input and facts (no expected key).
"""
import argparse
import hashlib
import json
import sys

FAMILY_SAMPLE_NO = 158
TASK_STATEMENT = "Maintain logistics records in accordance with corporate policies."

POLICY_NAMES = [
    "Harbor Retention Standard",
    "Northline Records Policy",
    "Meridian Document Control",
    "Cedar Logistics Retention Rule",
    "Summit Freight Archive Policy",
    "Bayview Records Directive",
]

CARRIERS = [
    "Harbor Supply Co",
    "Quill Freight",
    "Ironbridge Transport",
    "Pacific Lane Co",
    "Redwood Carriers",
    "Atlas Haulage",
    "Blue Fjord Logistics",
    "Keystone Express Co",
]

RECORD_PREFIXES = ["LR", "BOL", "SR"]

STATUS_CUES = {
    "complete": ["complete", "all fields"],
    "incomplete": ["incomplete", "pending"],
    "missing_fields": ["missing", "blank"],
}


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_int(v, commas):
    return f"{v:,}" if commas else str(v)


def make_date(seed, n, i):
    y = 2021 + h(seed, n, f"y{i}") % 4
    m = 1 + h(seed, n, f"m{i}") % 12
    d = 1 + h(seed, n, f"d{i}") % 28
    return f"{y:04d}-{m:02d}-{d:02d}"


def build_case(seed, n):
    policy = pick(POLICY_NAMES, seed, n, "pol")
    retention = pick([365, 540, 730, 1095], seed, n, "ret")
    count = 3 + h(seed, n, "cnt") % 5
    commas_style = h(seed, n, "commas") % 2 == 0
    layout = h(seed, n, "layout") % 3
    prefix = pick(RECORD_PREFIXES, seed, n, "pre")

    records = []
    statuses = list(STATUS_CUES.keys())
    for i in range(count):
        rid = f"{prefix}-{1000 + (h(seed, n, f'rid{i}') % 9000)}"
        date = make_date(seed, n, i)
        carrier = pick(CARRIERS, seed, n, f"car{i}")
        weight = 50 + h(seed, n, f"w{i}") % 4000
        weight_str = fmt_int(weight, commas_style and weight >= 1000)
        status = statuses[h(seed, n, f"st{i}") % 3]
        cue_list = STATUS_CUES[status]
        cue = cue_list[h(seed, n, f"cue{i}") % len(cue_list)]
        age = h(seed, n, f"age{i}") % 1500
        records.append({
            "record_id": rid,
            "shipment_date": date,
            "carrier": carrier,
            "weight_kg": weight,
            "status": status,
            "age_days": age,
            "_weight_str": weight_str,
            "_cue": cue,
        })

    facts = {
        "policy_name": policy,
        "retention_days": retention,
        "records": [
            {k: v for k, v in r.items() if not k.startswith("_")} for r in records
        ],
    }

    lines = []
    if layout == 0:
        lines.append(f"Policy: {policy}. Retention period {retention} days.")
        lines.append("Record | Ship date | Carrier | Weight kg | Status | Age (days)")
        for r in records:
            lines.append(
                f"{r['record_id']} | {r['shipment_date']} | {r['carrier']} | "
                f"{r['_weight_str']} | {r['_cue']} | {r['age_days']}"
            )
    elif layout == 1:
        lines.append(f"Records held under {policy} (retention {retention} days).")
        for r in records:
            lines.append(
                f"Shipment {r['record_id']} went out on {r['shipment_date']} via "
                f"{r['carrier']}, weighing {r['_weight_str']} kg. The file is {r['_cue']} "
                f"and is {r['age_days']} days old."
            )
    else:
        lines.append("Packet contents:")
        lines.append(f"Cover sheet - {policy}; retention rule {retention} days.")
        for r in records:
            lines.append(
                f"Log entry: {r['record_id']}, date {r['shipment_date']}, carrier "
                f"{r['carrier']}, gross {r['_weight_str']} kg, state {r['_cue']}, "
                f"age {r['age_days']} days."
            )
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build_case(args.seed, n)
        key = text.lower().split()
        key = " ".join(key)
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{FAMILY_SAMPLE_NO}-{n:02d}",
            "sample_no": FAMILY_SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
