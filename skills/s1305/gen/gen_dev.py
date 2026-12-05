import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1305

CLIENTS = [
    "Harbor Supply Co", "Maple Ridge Builders", "Oakline Homes LLC", "Cedar Point Remodel",
    "Westfield Property Group", "Brightwater Renovations", "Summit Lane Partners", "Riverbend Dental Clinic",
]
MATERIAL_NAMES = [
    "2x4 studs", "plywood sheet", "deck screws box", "cedar board", "joist hanger", "drywall sheet",
    "door hinge", "window casing", "concrete anchor", "laminate panel",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def money(x):
    return f"{x:,.2f}"


def make_row(seed, n):
    rnd = lambda salt, lo, hi: lo + (h(seed, n, salt) % (hi - lo + 1))
    client = pick(CLIENTS, seed, n, "client")
    k = 1 + rnd("nmat", 0, 3)
    materials = []
    for i in range(k):
        q = rnd(f"q{i}", 1, 40)
        up = rnd(f"u{i}", 3, 300) + (rnd(f"c{i}", 0, 99) / 100.0)
        up = round(up, 2)
        materials.append({"quantity": q, "unit_price": up, "name": pick(MATERIAL_NAMES, seed, n, f"m{i}")})
    labor_hours = rnd("hours", 2, 120)
    labor_rate = rnd("rate", 30, 95)
    markup_percent = rnd("mk", 0, 25)
    tax_percent = rnd("tax", 0, 9)

    facts = {
        "client": client,
        "materials": [{"quantity": m["quantity"], "unit_price": m["unit_price"]} for m in materials],
        "labor_hours": labor_hours,
        "labor_rate": labor_rate,
        "markup_percent": markup_percent,
        "tax_percent": tax_percent,
    }

    lines = []
    for m in materials:
        ext = m["quantity"] * m["unit_price"]
        lines.append(f"{m['name']}: {m['quantity']} at ${money(m['unit_price'])} each = ${money(ext)}")
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (
            f"Estimate request for {client}.\n"
            + "\n".join("- " + l for l in lines)
            + f"\nLabor: {labor_hours} hours at ${labor_rate}/hr.\n"
            + f"Markup {markup_percent}% on materials and labor. Sales tax {tax_percent}% on materials only."
        )
    elif style == 1:
        text = (
            f"Packet for client {client}. Material takeoff: "
            + "; ".join(lines)
            + f". Crew labor totals {labor_hours} billable hours, billed at {labor_rate} dollars per hour. "
            + f"Apply a markup of {markup_percent} percent; sales tax rate is {tax_percent} percent and covers materials only."
        )
    else:
        text = (
            "Job worksheet\n"
            + f"Client: {client}\n"
            + "Materials:\n"
            + "\n".join("  " + l for l in lines)
            + f"\nHours on site: {labor_hours}\nRate per hour: ${labor_rate}\n"
            + f"Markup rate: {markup_percent}%\nTax rate (materials only): {tax_percent}%"
        )
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = make_row(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
