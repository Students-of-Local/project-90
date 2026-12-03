import argparse
import hashlib
import json

PROJECTS = [
    "Harbor Supply Co lane 4",
    "Ridgeline Freight corridor B",
    "Pinecrest Cold Chain route 7",
    "Summit Rail transfer hub",
    "Lakeside Parts distribution loop",
    "Coastal Depot yard 2",
]

ITEMS = [
    ("Forklift lease", 1200.0, 2500.0),
    ("Dock labor", 35.5, 120.0),
    ("Reefer trailer rental", 300.0, 900.0),
    ("Warehouse racking", 150.0, 400.0),
    ("Fuel surcharge", 0.8, 3.0),
    ("Pallet jacks", 180.0, 450.0),
    ("Yard tractor lease", 900.0, 1800.0),
    ("Telematics subscription", 25.0, 75.0),
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_money(v, comma):
    if comma:
        return f"${int(round(v)):,}" if float(v).is_integer() else f"${v:,.2f}"
    return f"${v:.2f}"


def make_row(seed, n, task_sample_no):
    k = h(seed, n)
    project = PROJECTS[k % len(PROJECTS)]
    n_items = 2 + (k // 7) % 3
    start = (k // 13) % len(ITEMS)
    line_items = []
    for i in range(n_items):
        desc, lo, hi = ITEMS[(start + i) % len(ITEMS)]
        qty = 1 + h(seed, n, f"q{i}") % 12
        cost_units = round(lo + (h(seed, n, f"c{i}") % 1000) / 1000.0 * (hi - lo), 2)
        line_items.append({"description": desc, "quantity": qty, "unit_cost": cost_units})
    esc = round(1.0 + (h(seed, n, "e") % 60) / 10.0, 1)
    periods = 2 + h(seed, n, "p") % 4
    comma = (h(seed, n, "comma") % 2) == 0
    facts = {
        "project": project,
        "line_items": line_items,
        "escalation_percent": esc,
        "periods": periods,
    }
    lines = []
    if (h(seed, n, "lead") % 2) == 0:
        lines.append(f"Cost packet for {project}.")
    else:
        lines.append(f"Logistics cost packet, prepared for review of {project}.")
    lines.append("Line items (quantity x unit cost):")
    for it in line_items:
        lines.append(f"- {it['description']}: qty {it['quantity']} at {fmt_money(it['unit_cost'], comma)} per unit")
    style = h(seed, n, "style") % 3
    if style == 0:
        lines.append(f"Annual escalation rate: {esc}%.")
    elif style == 1:
        lines.append(f"Costs escalate {esc} percent per year.")
    else:
        lines.append(f"YTD escalation assumption: {esc}%.")
    lines.append(f"Forecast horizon: {periods} periods (years).")
    lines.append("Produce the cost estimate and forecast totals for this packet.")
    text = "\n".join(lines)
    return {
        "id": f"d-s{seed}-t{task_sample_no}-{n:02d}",
        "sample_no": task_sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n, 153)
        print(json.dumps(row, sort_keys=True))


if __name__ == "__main__":
    main()
