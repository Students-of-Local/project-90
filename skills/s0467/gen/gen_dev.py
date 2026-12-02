import argparse
import hashlib
import json
import sys

STANDARDS = [
    ("NEC-2020", ["NEC 2020", "NEC-2020"]),
    ("NEC-2017", ["NEC 2017", "NEC-2017"]),
    ("IEC-60364", ["IEC 60364", "IEC-60364"]),
    ("local-code", ["local code", "local amendments"]),
]

ITEMS = ["Conduit run", "Panel board", "Cable tray", "Junction box", "Breaker set", "Lighting fixture", "Grounding rod", "Outlet"]
PROJECTS = ["Harbor Lane Office Fit-Out", "Cedar Mill Clinic", "North Yard Warehouse", "Riverside Lab Annex", "Elm Street School Wing", "Pine Ridge Depot"]

def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)

def money(v):
    return f"{v:.2f}"

def build(seed, n):
    std_name, cues = STANDARDS[h(seed, n, 0) % len(STANDARDS)]
    cue = cues[h(seed, n, 1) % len(cues)]
    project = PROJECTS[h(seed, n, 2) % len(PROJECTS)]
    sheets_total = 4 + h(seed, n, 3) % 30
    sheets_nonconf = h(seed, n, 4) % (sheets_total // 2 + 1)
    nlines = 1 + h(seed, n, 5) % 4
    lines = []
    for i in range(nlines):
        item = ITEMS[h(seed, n, 10 + i) % len(ITEMS)]
        qty = 1 + h(seed, n, 20 + i) % 200
        cents = 50 + h(seed, n, 30 + i) % 90000
        unit = round(cents / 100.0, 2)
        lines.append({"item": item, "quantity": qty, "unit_cost": unit})
    true_total = sum(l["quantity"] * l["unit_cost"] for l in lines)
    true_total = round(true_total, 2)
    if h(seed, n, 40) % 2 == 0:
        stated = true_total
    else:
        stated = round(true_total + (1 + h(seed, n, 41) % 500), 2)
    line_txt = "; ".join(f"{l['item']} qty {l['quantity']} at ${money(l['unit_cost'])} each" for l in lines)
    styles = [
        f"Project {project}. Governing standard: {cue}. Drawing set has {sheets_total} sheets, {sheets_nonconf} of which are nonconforming. Estimate lines: {line_txt}. Stated estimate total ${money(stated)}.",
        f"Review request for {project}: the set totals {sheets_total} sheets with {sheets_nonconf} nonconforming sheets under {cue}. Estimate items are {line_txt}. The estimate states a total of ${money(stated)}.",
        f"{project} | standard {cue} | sheets {sheets_total} | nonconforming {sheets_nonconf} | lines: {line_txt} | stated total ${money(stated)}",
    ]
    text = styles[h(seed, n, 50) % len(styles)]
    facts = {
        "project_name": project,
        "standard": std_name,
        "sheets_total": sheets_total,
        "sheets_nonconforming": sheets_nonconf,
        "estimate_lines": lines,
        "stated_total": stated,
    }
    return text, facts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_no = 467
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t{sample_no}-{n:02d}", "sample_no": sample_no, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")

if __name__ == "__main__":
    main()
