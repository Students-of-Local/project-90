import argparse
import hashlib
import json

SITES = [
    "Northfield Ridge", "Cedar Hollow Wind", "Basalt Flats", "Harrow Point",
    "Silver Mesa Farm", "Lantern Bluffs", "Crestwater Array", "Ember Plain",
    "Ostrander Knoll", "Verdant Gap",
]
REPAIR_PHRASES = ["repair", "corrective repair", "corrective"]
PM_PHRASES = ["preventive", "preventive maintenance", "scheduled maintenance"]
DESCRIPTIONS = [
    "Blade inspection and gearbox service on turbines {a} and {b}.",
    "Tower bolt torque check across the array.",
    "Crane rental for nacelle work.",
    "Annual lubrication round.",
    "Pitch controller replacement after fault.",
    "Quarterly inspection visits.",
]


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def money(v):
    return f"${v:,.2f}"


def build(seed, n):
    site = SITES[h(seed, n, 0) % len(SITES)]
    count = 2 + h(seed, n, 1) % 3
    items = []
    for i in range(count):
        cat_is_repair = (h(seed, n, 10 + i) % 2) == 0
        if cat_is_repair:
            phrase = REPAIR_PHRASES[h(seed, n, 20 + i) % len(REPAIR_PHRASES)]
            cat = "repair"
        else:
            phrase = PM_PHRASES[h(seed, n, 30 + i) % len(PM_PHRASES)]
            cat = "preventive_maintenance"
        cents = h(seed, n, 40 + i) % 900000 + 500
        cost = round(cents / 100.0, 2)
        items.append({"category": cat, "cost": cost, "phrase": phrase})
    style = h(seed, n, 99) % 3
    parts = []
    for it in items:
        if style == 0:
            parts.append(f"{it['phrase']} work at {money(it['cost'])}")
        elif style == 1:
            parts.append(f"{money(it['cost'])} for {it['phrase']}")
        else:
            parts.append(f"{it['phrase']} cost {it['cost']:.2f} dollars")
    desc = DESCRIPTIONS[h(seed, n, 2) % len(DESCRIPTIONS)].format(a=3, b=7)
    text = (f"Site: {site}. Operations ledger for the period. "
            f"Line items: {'; '.join(parts)}. Note: {desc}")
    facts = {
        "site": site,
        "items": [{"category": it["category"], "cost": it["cost"]} for it in items],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_no = 71
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{sample_no}-{n:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
