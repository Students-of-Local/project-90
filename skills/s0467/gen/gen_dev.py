#!/usr/bin/env python3
"""Development case generator for family s0467.

Prints N rows per sample_no for seeds given on the command line.
"""
import argparse
import hashlib
import json
import sys

FAMILY_SAMPLE_NOS = [467]

PROJECTS = [
    "Larkfield Annex",
    "Harbor Supply Co Warehouse",
    "Cedar Ridge Clinic",
    "Millbrook Library Wing",
    "Northgate Depot",
    "Quarry Hill Lab",
    "Sable Creek School",
    "Terrace Park Pavilion",
]

ITEMS = [
    ("Duplex Receptacle 20A", 18.5),
    ("LED Troffer 2x4", 86.25),
    ("Conduit EMT 3/4 in", 2.1),
    ("Wall Switch Single Pole", 9.75),
    ("Junction Box 4 in", 4.2),
    ("Panel Board Breaker 20A", 31.0),
    ("Exit Sign LED", 54.4),
    ("Occupancy Sensor", 42.0),
]

AWG_ORDER = ["14", "12", "10", "8", "6"]
AWG_AMP = {"14": 15, "12": 20, "10": 30, "8": 40, "6": 55}
AWG_CUES = {"14": "14 AWG", "12": "12 AWG", "10": "10 AWG", "8": "8 AWG", "6": "6 AWG"}
BREAKERS = [15, 20, 30, 40]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def make_circuits(seed, n):
    count = 2 + h(seed, n, "cc") % 3
    circuits = []
    for i in range(count):
        breaker = pick(seed, n, f"b{i}", BREAKERS)
        awg = pick(seed, n, f"w{i}", AWG_ORDER)
        # load between 50% and 100% of breaker, sometimes forcing violations
        frac = 50 + h(seed, n, f"l{i}") % 56  # 50..105
        load = round(breaker * frac / 100.0, 1)
        circuits.append({
            "circuit_id": f"C-{i + 1}" if h(seed, n, "pfx") % 2 == 0 else f"P1-{i + 3}",
            "breaker_amps": breaker,
            "wire_awg": awg,
            "load_amps": load,
        })
    return circuits


def make_estimate(seed, n):
    count = 2 + h(seed, n, "ec") % 3
    lines = []
    for i in range(count):
        name, unit = ITEMS[h(seed, n, f"it{i}") % len(ITEMS)]
        dcount = 4 + h(seed, n, f"dc{i}") % 30
        qty = dcount if h(seed, n, f"qm{i}") % 3 else max(1, dcount - 2)
        amount = round(qty * unit, 2)
        if h(seed, n, f"am{i}") % 4 == 0:
            amount = round(amount + 10.0, 2)
        lines.append({
            "item": name,
            "drawing_count": dcount,
            "estimate_qty": qty,
            "unit_cost": unit,
            "stated_amount": amount,
        })
    return lines


def make_case(seed, n):
    project = pick(seed, n, "proj", PROJECTS)
    drawing = f"E-{100 + h(seed, n, 'dn') % 400}"
    circuits = make_circuits(seed, n)
    lines = make_estimate(seed, n)
    total = round(sum(l["stated_amount"] for l in lines), 2)
    if h(seed, n, "tot") % 3 == 0:
        total = round(total + 25.0, 2)
    facts = {
        "project_name": project,
        "drawing_number": drawing,
        "circuits": circuits,
        "estimate_lines": lines,
        "stated_total": total,
    }

    # render document
    layout = h(seed, n, "layout") % 3
    parts = []
    parts.append(f"Sheet {drawing} - {project}" if layout != 1 else f"Title block: {project}, drawing {drawing}")
    parts.append("Circuit schedule:")
    for c in circuits:
        awg_txt = AWG_CUES[c["wire_awg"]] if h(seed, n, c["circuit_id"]) % 2 else f"#{c['wire_awg']}"
        parts.append(f"  {c['circuit_id']}  breaker {c['breaker_amps']}A  wire {awg_txt}  connected load {c['load_amps']}A")
    parts.append("Cost estimate:")
    for l in lines:
        parts.append(
            f"  {l['item']}: takeoff {l['drawing_count']} drawn, estimate qty {l['estimate_qty']} @ ${l['unit_cost']} = ${l['stated_amount']}"
        )
    grand = f"${total:,.2f}" if h(seed, n, "comma") % 2 else f"{total}"
    parts.append(f"Estimate grand total: {grand}")
    text = "\n".join(parts)
    return text, facts


def rows_for(seed, per_task):
    out = []
    for sample_no in FAMILY_SAMPLE_NOS:
        for n in range(per_task):
            text, facts = make_case(seed, n + sample_no * 1000)
            out.append({
                "id": f"d-s{seed}-t{sample_no}-{n:02d}",
                "sample_no": sample_no,
                "input": text,
                "facts": facts,
            })
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args(argv)
    for row in rows_for(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
