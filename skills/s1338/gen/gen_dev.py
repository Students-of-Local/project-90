import argparse
import hashlib
import json
import sys

FAMILY = "s1338"
TASK_SAMPLE = 1338

CUSTOMERS = [
    "Harbor Supply Co", "Mill Creek Landscaping", "Ridgeview Farms", "Oakline Property Services",
    "Bluebird Nursery", "Summit Lawn Care", "Pinecrest HOA", "Delta Grounds LLC",
]
EQUIPMENT = [
    "Trimax 26 Brushcutter", "Greenmow 21 Push Mower", "Vortex 40 Chainsaw", "Ridgeline 18 Tiller",
    "Aeroblade 24 Leaf Blower", "Torque 9 Generator", "Prolift 30 Hedge Trimmer", "Cropmaster 52 Zero Turn",
]
REPAIRS = [
    "Replaced spark plug", "Cleaned carburetor jets", "Adjusted valve clearance", "Replaced air filter",
    "Sharpened blade", "Replaced fuel line", "Tuned idle screw", "Replaced starter rope",
    "Drained and replaced oil", "Replaced drive belt",
]
PARTS = [
    "Spark plug", "Fuel filter", "Air filter", "Carburetor gasket kit", "Fuel line",
    "Drive belt", "Starter rope", "Blade bolt", "Oil filter", "Shear pin",
]

STYLES = ["register", "prose", "packet"]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def fmt_hours(x):
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return s if s else "0"


def build(seed, n):
    k = lambda tag, m: h(seed, n, tag) % m
    customer = CUSTOMERS[k("c", len(CUSTOMERS))]
    equipment = EQUIPMENT[k("e", len(EQUIPMENT))]
    n_log = 1 + k("nl", 3)
    n_parts = 1 + k("np", 3)
    log = []
    used = set()
    for i in range(n_log):
        r = REPAIRS[(k(f"r{i}", len(REPAIRS)) + i) % len(REPAIRS)]
        while r in used:
            r = REPAIRS[(REPAIRS.index(r) + 1) % len(REPAIRS)]
        used.add(r)
        hours = (1 + k(f"h{i}", 8)) * 0.25
        log.append({"repair": r, "hours": hours})
    parts = []
    pused = set()
    for i in range(n_parts):
        p = PARTS[(k(f"p{i}", len(PARTS)) + i) % len(PARTS)]
        while p in pused:
            p = PARTS[(PARTS.index(p) + 1) % len(PARTS)]
        pused.add(p)
        parts.append({"name": p, "quantity": 1 + k(f"q{i}", 3)})
    facts = {"customer": customer, "equipment": equipment, "log": log, "parts": parts}
    style = STYLES[k("style", len(STYLES))]
    lines = []
    if style == "register":
        lines.append(f"WORK ORDER | Customer: {customer} | Equipment: {equipment}")
        lines.append("Technician log:")
        for e in log:
            lines.append(f"  - {e['repair']} | labor {fmt_hours(e['hours'])} hr")
        lines.append("Parts issued:")
        for p in parts:
            lines.append(f"  - {p['name']} | qty {p['quantity']}")
    elif style == "prose":
        lines.append(f"Repair note for {customer}. The unit is a {equipment}.")
        steps = "; ".join(f"{e['repair']} ({fmt_hours(e['hours'])} hours)" for e in log)
        lines.append(f"Work done: {steps}.")
        pl = ", ".join(f"{p['quantity']} x {p['name']}" for p in parts)
        lines.append(f"Parts consumed: {pl}.")
    else:
        lines.append("Packet of service documents.")
        lines.append(f"Doc 1 - Customer: {customer}")
        lines.append(f"Doc 2 - Equipment model: {equipment}")
        lines.append("Doc 3 - Labor entries:")
        for e in log:
            lines.append(f"  {e['repair']}: {fmt_hours(e['hours'])} h")
        lines.append("Doc 4 - Parts line items:")
        for p in parts:
            lines.append(f"  {p['quantity']} pc {p['name']}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
