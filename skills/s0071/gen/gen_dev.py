import argparse
import hashlib
import json
import sys

SITES = [
    "Harbor Ridge Wind Farm",
    "Cedar Plateau Wind Park",
    "North Meadow Turbines",
    "Silver Creek Wind Station",
    "Lakeshore Wind Array",
    "Prairie Gap Wind Project",
    "Eastfield Wind Complex",
    "Stonebrook Wind Farm",
]

REPAIR_PHRASES = ["repair", "repairs", "repair work"]
PM_PHRASES = ["preventive maintenance", "preventive"]


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def build(seed, n, idx):
    site = SITES[h(seed, n, 0) % len(SITES)]
    # ensure varied site names too
    if h(seed, n, 1) % 3 == 0:
        site = site + " Phase " + str(1 + h(seed, n, 2) % 4)
    n_items = 2 + h(seed, n, 3) % 2
    cats = ["repair", "preventive_maintenance"]
    items = []
    for j in range(n_items):
        cat = cats[(h(seed, n, 10 + j) + j) % 2]
        qty = 1 + h(seed, n, 20 + j) % 40
        unit = 100 + (h(seed, n, 30 + j) % 9000) + (h(seed, n, 40 + j) % 100) / 100.0
        items.append((cat, qty, unit))
    pct = (h(seed, n, 50) % 25) + (h(seed, n, 51) % 10) / 10.0
    # wording variety
    style = h(seed, n, 60) % 4
    if style == 0:
        lines = []
        for cat, qty, unit in items:
            phrase = REPAIR_PHRASES[h(seed, n, 70) % 3] if cat == "repair" else PM_PHRASES[h(seed, n, 71) % 2]
            lines.append(f"{qty} {phrase} jobs at ${unit:,.2f} per unit")
        body = "; ".join(lines)
        text = f"Site: {site}. Line items: {body}. Contingency {pct:g}%."
    elif style == 1:
        parts = []
        for cat, qty, unit in items:
            label = "repair" if cat == "repair" else "preventive maintenance"
            parts.append(f"{label}, quantity {qty}, unit cost {unit:.2f} dollars")
        text = f"Wind operations estimate for {site}. " + " and ".join(parts) + f". Add a contingency of {pct:g} percent."
    elif style == 2:
        rows = []
        for cat, qty, unit in items:
            label = "repair" if cat == "repair" else "preventive maintenance"
            rows.append(f"- {label}: {qty} units @ ${unit:,.2f}")
        text = f"Please estimate costs for {site}.\n" + "\n".join(rows) + f"\nContingency: {pct:g}%"
    else:
        parts = []
        for cat, qty, unit in items:
            label = "repair" if cat == "repair" else "preventive maintenance"
            parts.append(f"{qty} {label} at {unit:.2f} each")
        text = f"{site} costs: " + ", ".join(parts) + f". Contingency is {pct:g}%."
    facts = {
        "site": site,
        "items": [
            {"category": c, "quantity": q, "unit_cost": round(u, 2)} for c, q, u in items
        ],
        "contingency_percent": float(pct),
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = sys.stdout
    for n in range(a.per_task):
        text, facts = build(a.seed, n, 0)
        row = {
            "id": f"d-s{a.seed}-t71-{n:02d}",
            "sample_no": 71,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
