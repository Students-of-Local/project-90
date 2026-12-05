import argparse
import hashlib
import json
import sys

CLIENTS = ["Harbor Supply Co", "Maple Ridge LLC", "Northgate Builders", "Pine Hollow Inc", "Riverbend Homes", "Cedar Point Trust", "Summit Property Group", "Oakfield Estates"]
JOBS = ["Deck Rebuild", "Kitchen Cabinets", "Porch Repair", "Garage Framing", "Stair Replacement", "Shed Build", "Loft Conversion", "Fence Install"]
ITEMS = ["Pressure treated 2x6", "Deck screws box", "Plywood 3/4 sheet", "Hinge set", "Cedar fascia board", "Joist hanger", "Drywall sheet", "Lag bolt pack", "Concrete mix bag", "Trim molding"]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def money(x, commas):
    if commas and abs(x) >= 1000:
        return f"{x:,.2f}"
    return f"{x:.2f}"


def build(seed, n):
    k = h(seed, n, "k")
    client = CLIENTS[k % len(CLIENTS)]
    job = JOBS[(k // 7) % len(JOBS)]
    nm = 2 + (k // 13) % 3
    materials = []
    for i in range(nm):
        it = ITEMS[(k // (17 + i)) % len(ITEMS)]
        if any(m["item"] == it for m in materials):
            it = ITEMS[(k // (29 + i)) % len(ITEMS)]
        qty = 1 + (h(seed, n, f"q{i}") % 60)
        uc = round(3 + (h(seed, n, f"u{i}") % 9000) / 100, 2)
        materials.append({"item": it, "quantity": qty, "unit_cost": uc})
    labor_hours = 4 + (h(seed, n, "lh") % 120)
    labor_rate = 35 + (h(seed, n, "lr") % 50)
    markup = [10, 12, 15, 18, 20, 25][h(seed, n, "mk") % 6]
    commas = (h(seed, n, "c") % 2) == 0
    layout = h(seed, n, "lay") % 3
    lines = []
    if layout == 0:
        lines.append(f"Client: {client}")
        lines.append(f"Job: {job}")
        lines.append("Material lines (item | qty | unit cost):")
        for m in materials:
            lines.append(f"  {m['item']} | {m['quantity']} | {money(m['unit_cost'], commas)}")
        lines.append(f"Labor: {labor_hours} hours at {money(labor_rate, False)} per hour")
        lines.append(f"Markup: {markup}%")
    elif layout == 1:
        parts = [f"Estimate request from {client} for the {job} project."]
        mats = "; ".join(f"{m['quantity']} x {m['item']} at {money(m['unit_cost'], commas)} each" for m in materials)
        parts.append(f"Materials: {mats}.")
        parts.append(f"Crew labor is {labor_hours} hours billed at {money(labor_rate, False)} an hour, and the markup applied is {markup} percent.")
        lines.append(" ".join(parts))
    else:
        lines.append("Work order packet")
        lines.append(f"Doc 1 - scope: {job} for {client}")
        lines.append("Doc 2 - supplier sheet:")
        for m in materials:
            lines.append(f"  {m['item']}, qty {m['quantity']}, price {money(m['unit_cost'], commas)}")
        lines.append(f"Doc 3 - time and margin: {labor_hours} labor hrs, rate {money(labor_rate, False)}/hr, markup {markup}%")
    text = "\n".join(lines)
    facts = {
        "client": client,
        "job": job,
        "materials": materials,
        "labor_hours": labor_hours,
        "labor_rate": labor_rate,
        "markup_percent": markup,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    out = []
    sample_no = 1305
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        rid = f"d-s{a.seed}-t{sample_no}-{n:02d}"
        out.append({"id": rid, "sample_no": sample_no, "input": text, "facts": facts})
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
