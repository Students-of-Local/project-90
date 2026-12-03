import argparse
import hashlib
import json
import sys

SEED_TAG = None

MODELS = [
    "Trailcrest Voyager 28",
    "Northfield Compass 24",
    "Ridgeline Nomad 31",
    "Cedarwind Explorer 26",
    "Harbor Lantern 22",
]

PARTS = [
    ("Water pump assembly", "WP"),
    ("Gasket set", "GS"),
    ("Fuel filter", "FF"),
    ("Brake pad set", "BP"),
    ("Battery terminal kit", "BT"),
    ("Thermostat", "TH"),
    ("Air filter element", "AF"),
    ("Wiper blade pair", "WB"),
]

STEPS = [
    "Drain coolant from the lines",
    "Replace the water pump",
    "Inspect the drive belt",
    "Torque the mounting bolts",
    "Refill and bleed the cooling system",
    "Test run and check for leaks",
    "Disconnect the battery",
    "Clean the terminal contacts",
]

TAX_RATES = [5, 6, 7, 8, 9]


def h(key):
    return int(hashlib.sha256(key.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def money(x):
    return f"{x:.2f}"


def build(seed, n):
    k = f"{seed}-{n}"
    model = pick(MODELS, k + "m")
    nparts = 1 + h(k + "np") % 3
    parts = []
    used = set()
    for i in range(nparts):
        name, code = PARTS[h(f"{k}p{i}") % len(PARTS)]
        if name in used:
            continue
        used.add(name)
        num = f"{code}-{1000 + h(f'{k}pn{i}') % 8999}-{'ABC'[h(f'{k}s{i}') % 3]}"
        qty = 1 + h(f"{k}q{i}") % 3
        price = round(5 + (h(f"{k}u{i}") % 9500) / 100, 2)
        parts.append({"part_name": name, "part_number": num, "quantity": qty, "unit_price": price})
    labor_hours = round(0.5 + (h(k + "lh") % 40) / 4, 1)
    labor_rate = 70 + (h(k + "lr") % 6) * 5
    tax_rate = pick(TAX_RATES, k + "t")
    nsteps = 2 + h(k + "ns") % 3
    steps = []
    for i in range(nsteps):
        steps.append({"step_no": i + 1, "action": pick(STEPS, f"{k}st{i}")})
    facts = {
        "vehicle_model": model,
        "parts": parts,
        "labor_hours": labor_hours,
        "labor_rate": labor_rate,
        "tax_rate": tax_rate,
        "procedure_steps": steps,
    }
    style = h(k + "style") % 3
    lines = []
    if style == 0:
        lines.append(f"WORK ORDER - {model}")
        lines.append("Parts table:")
        for p in parts:
            lines.append(f"  {p['part_number']} | {p['part_name']} | qty {p['quantity']} | unit ${money(p['unit_price'])}")
        lines.append(f"Labor: {labor_hours} hours at ${labor_rate}/hr")
        lines.append(f"Sales tax on parts: {tax_rate}%")
        lines.append("Procedure:")
        for s in steps:
            lines.append(f"  {s['step_no']}. {s['action']}")
    elif style == 1:
        p0 = parts[0]
        lines.append(f"Shop note for the {model} service visit. We need {p0['quantity']} of part {p0['part_number']} ({p0['part_name']}) at ${money(p0['unit_price'])} each.")
        for p in parts[1:]:
            lines.append(f"Also order {p['quantity']} x {p['part_name']}, catalog {p['part_number']}, unit price ${money(p['unit_price'])}.")
        lines.append(f"The job is quoted at {labor_hours} labor hours with the shop rate of ${labor_rate} an hour. Parts carry {tax_rate} percent tax.")
        lines.append("Steps to follow in order: " + "; ".join(f"({s['step_no']}) {s['action']}" for s in steps) + ".")
    else:
        lines.append(f"Packet for {model}")
        lines.append("Doc A - parts register:")
        for p in parts:
            lines.append(f"{p['part_number']}\t{p['part_name']}\t{p['quantity']}\t{money(p['unit_price'])}")
        lines.append(f"Doc B - labor: hours {labor_hours}, rate {labor_rate} per hour")
        lines.append(f"Doc C - tax rate {tax_rate} percent")
        lines.append("Doc D - procedure list:")
        for s in steps:
            lines.append(f"Step {s['step_no']}: {s['action']}")
    text = "\n".join(lines)
    return {
        "id": f"d-s{seed}-t1316-{n:02d}",
        "sample_no": 1316,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
