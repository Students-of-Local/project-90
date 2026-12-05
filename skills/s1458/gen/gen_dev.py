#!/usr/bin/env python3
"""Development case generator for family s1458.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
Deterministic for a given seed; no randomness module is used.
"""
import argparse
import hashlib
import json

SAMPLE_NO = 1458

FIRST_NAMES = ["Marlow", "Teodora", "Ansel", "Priya", "Corin", "Ilse", "Dashiell", "Yusra", "Benedek", "Noor"]
LAST_NAMES = ["Greaves", "Okafor", "Lindqvist", "Ramirez", "Haddad", "Varga", "Pemberton", "Sato", "Duarte", "Keane"]
CARGO_ITEMS = ["Ceramic tiles", "Copper pipe", "Bagged cement", "Steel rebar", "Frozen peas", "Paper reams", "Glass panels", "Lumber bundles", "Canned goods", "Auto parts"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_case(seed, n):
    driver = f"{pick(FIRST_NAMES, seed, n, 'fn')} {pick(LAST_NAMES, seed, n, 'ln')}"
    unit = 10 + h(seed, n, 'unit') % 80
    vehicle = f"Unit {unit}"
    day0 = 1 + h(seed, n, 'day') % 20

    n_logs = 2 + h(seed, n, 'nlog') % 3
    logs = []
    for i in range(n_logs):
        hours_tenths = 40 + h(seed, n, f'hrs{i}') % 90  # 4.0 .. 12.9 hours
        hours = hours_tenths / 10.0
        # exact limit boundary sometimes: 11.0 is compliant (within limit)
        status = "compliant" if hours <= 11.0 else "noncompliant"
        logs.append({
            "date": f"2026-03-{day0 + i:02d}",
            "hours_driven": hours,
            "status": status,
        })

    n_cargo = 2 + h(seed, n, 'ncargo') % 3
    cargo = []
    for i in range(n_cargo):
        w = round(100 + (h(seed, n, f'w{i}') % 190000) / 10.0, 1)
        if w == int(w):
            w = int(w)
        cargo.append({
            "item": CARGO_ITEMS[(h(seed, n, f'item{i}')) % len(CARGO_ITEMS)],
            "weight_kg": w,
        })

    subtotal = 200 + h(seed, n, 'sub') % 9000
    tax_rate = [5, 6, 7, 8, 9.5, 10][h(seed, n, 'tax') % 6]

    facts = {
        "driver": driver,
        "vehicle": vehicle,
        "log_entries": logs,
        "cargo_lines": cargo,
        "billing": {"subtotal": float(subtotal), "tax_rate": float(tax_rate)},
    }

    # Surface variety: layout style chosen per case.
    style = h(seed, n, 'style') % 3
    lines = []
    if style == 0:
        lines.append(f"VEHICLE LOG - {driver}")
        lines.append(f"Vehicle: {vehicle}")
        for e in logs:
            label = "within limit" if e["status"] == "compliant" else "over limit"
            lines.append(f"{e['date']} | hours {e['hours_driven']} | {label}")
        lines.append("CARGO MANIFEST")
        for c in cargo:
            lines.append(f"{c['item']} {c['weight_kg']} kg")
        lines.append(f"Billing subtotal ${subtotal:,} with tax {tax_rate}%")
    elif style == 1:
        lines.append(f"Trip record for {driver} driving {vehicle}.")
        parts = []
        for e in logs:
            label = "ok" if e["status"] == "compliant" else "violation"
            parts.append(f"on {e['date']} the driver logged {e['hours_driven']} hours, {label}")
        lines.append("; ".join(parts) + ".")
        cargo_txt = ", ".join(f"{c['item']} weighing {c['weight_kg']} kg" for c in cargo)
        lines.append(f"Cargo carried: {cargo_txt}.")
        lines.append(f"The billing statement shows a subtotal of {subtotal} dollars and tax of {tax_rate} percent.")
    else:
        lines.append("Packet:")
        lines.append(f"Doc 1 - driver {driver}, {vehicle}")
        for e in logs:
            label = "within limit" if e["status"] == "compliant" else "over limit"
            lines.append(f"  {e['date']}: {e['hours_driven']} h ({label})")
        lines.append("Doc 2 - cargo")
        for c in cargo:
            lines.append(f"  {c['item']}: {c['weight_kg']} kg")
        lines.append(f"Doc 3 - billing subtotal {subtotal} USD, tax rate {tax_rate}%")

    text = "\n".join(lines)
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        case = make_case(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": case["input"],
            "facts": case["facts"],
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
