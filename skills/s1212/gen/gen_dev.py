#!/usr/bin/env python3
"""Development case generator for skill family s1212.

Prints N JSON rows per sample_no for seed S. No randomness module; choices are
derived from sha256 of seed and index.
"""
import argparse
import hashlib
import json
import sys

FAMILY_SAMPLE_NOS = [1212]

WORK_TYPES = {
    "printing": ["print", "printing"],
    "copying": ["copy", "copies", "copying"],
    "collating": ["collate", "collating"],
    "binding": ["bind", "binding"],
    "laminating": ["laminate", "laminating"],
    "mailing_prep": ["mailing", "insert", "fold"],
    "other": ["other"],
}

MATERIAL_NAMES = [
    "Bond paper 20lb",
    "Toner cartridge",
    "Glossy cover stock",
    "Laminating pouches",
    "Binding coil 3/8in",
    "Envelope #10",
    "Staples box",
    "Index tabs",
]

UNITS = ["sheets", "pages", "sets", "copies", "booklets"]

CUSTOMERS = ["Northfield Dental", "Pine Ridge Realty", "Calder Logistics", "Ashworth Clinic"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, style):
    if style % 2 == 0 and v >= 1000:
        return f"{v:,}"
    return str(v)


def build_row(seed, n, idx):
    wt_keys = list(WORK_TYPES.keys())
    work_type = wt_keys[(h(seed, n, "wt") + idx) % len(wt_keys)]
    cue = pick(WORK_TYPES[work_type], seed, n, "cue")

    order_num = f"JO-{1000 + (h(seed, n, 'ord') % 8999)}"
    quantity = 100 + (h(seed, n, "qty") % 9000) * 10
    unit = pick(UNITS, seed, n, "unit")
    customer = pick(CUSTOMERS, seed, n, "cust")

    n_mat = 1 + (h(seed, n, "nmat") % 3)
    mats = []
    for k in range(n_mat):
        name = MATERIAL_NAMES[(h(seed, n, f"m{k}") % len(MATERIAL_NAMES))]
        amt = 1 + (h(seed, n, f"a{k}") % 3000)
        if name in [m[0] for m in mats]:
            continue
        mats.append((name, amt))
    style = h(seed, n, "style") % 3
    numstyle = h(seed, n, "numstyle")

    qty_s = fmt_num(quantity, numstyle)
    mat_lines = [f"{nm} x {fmt_num(a, numstyle + i)}" for i, (nm, a) in enumerate(mats)]

    if style == 0:
        text = (
            f"Job order {order_num} for {customer}. Work: {cue} job, {qty_s} {unit} to produce. "
            f"Materials: " + "; ".join(mat_lines) + "."
        )
    elif style == 1:
        rows = ["| Field | Value |", "|---|---|", f"| Order | {order_num} |",
                f"| Customer | {customer} |", f"| Operation | {cue} |",
                f"| Run qty | {qty_s} {unit} |"]
        for nm, a in mats:
            rows.append(f"| Material | {nm}: {fmt_num(a, numstyle)} |")
        text = "\n".join(rows)
    else:
        text = (
            f"Packet (2 docs).\nDoc A: order {order_num}, customer {customer}, "
            f"job type {cue}.\nDoc B: run quantity {qty_s} {unit}. Stock needed: "
            + ", ".join(f"{nm} ({fmt_num(a, numstyle)})" for nm, a in mats) + "."
        )

    facts = {
        "order_number": order_num,
        "work_type": work_type,
        "quantity": quantity,
        "unit": unit,
        "materials": [{"name": nm, "amount": a} for nm, a in mats],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    per = args.per_task
    out = sys.stdout
    for sn in FAMILY_SAMPLE_NOS:
        for n in range(per):
            text, facts = build_row(seed, n, sn)
            row = {
                "id": f"d-s{seed}-t{sn}-{n:02d}",
                "sample_no": sn,
                "input": text,
                "facts": facts,
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
