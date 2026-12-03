import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1338
TASK_ID = "13777"

CUSTOMERS = [
    "Harbor Supply Co", "Maple Ridge Farms", "Eastwood Landscaping", "Tom Alvarez",
    "Greenway Parks Dept", "Pine Hollow LLC", "Ruth Kimura", "Northfield Orchards",
]
EQUIPMENT = [
    "Kestrel 22 Mower", "Sparrow 18 Trimmer", "Falcon 540 Tiller", "Osprey 20 Blower",
    "Heron 24 Mower", "Wren 12 Edger", "Condor 30 Chipper", "Merlin 16 Snowblower",
]
REPAIRS = [
    "replaced carburetor and air filter",
    "changed spark plug and oil",
    "sharpened blade and replaced belt",
    "rebuilt fuel pump",
    "replaced starter rope and pulley",
    "tuned engine and replaced fuel line",
]
PARTS = [
    ("carburetor assembly", 42.5), ("air filter", 6.25), ("spark plug", 3.8),
    ("drive belt", 18.4), ("fuel line", 2.9), ("starter rope", 4.15),
    ("blade bolt kit", 7.6), ("fuel filter", 3.3), ("oil filter", 5.05),
]
CUE_FORMATS = ["register", "prose", "packet"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def money(v):
    return f"${v:.2f}"


def build(seed, n):
    k = h(seed, n, 0)
    customer = CUSTOMERS[k % len(CUSTOMERS)]
    equipment = EQUIPMENT[(k // 7) % len(EQUIPMENT)]
    repair = REPAIRS[(k // 13) % len(REPAIRS)]
    labor_tenths = 5 + (h(seed, n, 1) % 40)
    labor = labor_tenths / 10.0
    nparts = 1 + (h(seed, n, 2) % 3)
    parts = []
    for i in range(nparts):
        name, price = PARTS[h(seed, n, 10 + i) % len(PARTS)]
        qty = 1 + (h(seed, n, 20 + i) % 3)
        parts.append({"part_name": name, "quantity": qty, "unit_price": price})
    fmt = CUE_FORMATS[h(seed, n, 3) % len(CUE_FORMATS)]
    lines = []
    if fmt == "register":
        lines.append(f"WORK ORDER | Customer: {customer} | Equipment: {equipment}")
        lines.append(f"Tech notes: {repair}. Labor hrs {labor:.1f}.")
        lines.append("Parts list:")
        for p in parts:
            lines.append(f"  {p['part_name']} qty {p['quantity']} @ {money(p['unit_price'])} each")
    elif fmt == "prose":
        lines.append(f"Service visit for {customer}. The {equipment} came in; the tech {repair}.")
        lines.append(f"Total labor came to {labor:.1f} hours.")
        part_txt = ", ".join(f"{p['quantity']} x {p['part_name']} at {money(p['unit_price'])}" for p in parts)
        lines.append(f"Parts used: {part_txt}.")
    else:
        lines.append("Packet of service documents")
        lines.append(f"Doc 1 - intake: client {customer}, unit {equipment}.")
        lines.append(f"Doc 2 - tech log: {repair}; labor {labor:.1f} h.")
        for p in parts:
            lines.append(f"Doc 3 - parts slip: {p['part_name']} x{p['quantity']}, unit price {money(p['unit_price'])}.")
    text = "\n".join(lines)
    facts = {
        "customer": customer,
        "equipment": equipment,
        "repair_summary": repair,
        "labor_hours": labor,
        "parts": parts,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    out = []
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
