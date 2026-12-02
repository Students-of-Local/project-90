import argparse
import hashlib
import json
import sys

PLANTS = [
    "Riverside Biomass Station",
    "Northfield Biomass Plant",
    "Cedar Ridge Energy Facility",
    "Harbor Point Biomass Unit",
    "Milltown Fuel Works",
    "Eastgate Biomass Station",
]

PARTS = [
    "Feed auger bearing",
    "Boiler gasket set",
    "Ash conveyor chain",
    "Induced draft fan belt",
    "Grate drive sprocket",
    "Pressure gauge 0-200 psi",
    "Fuel metering seal",
    "Cyclone rotary valve vane",
    "Water level sensor",
    "Lubricating oil filter",
    "Refractory cement bag",
    "Steam trap repair kit",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, idx):
    key = f"{seed}-{sample_no}-{idx}"
    plant = PLANTS[h(seed, idx, "plant") % len(PLANTS)]
    n_items = 2 + h(seed, idx, "n") % 3
    items = []
    used = set()
    for j in range(n_items):
        pi = h(seed, idx, f"part{j}") % len(PARTS)
        while pi in used:
            pi = (pi + 1) % len(PARTS)
        used.add(pi)
        reorder_point = 2 + h(seed, idx, f"rp{j}") % 10
        on_hand = h(seed, idx, f"oh{j}") % (reorder_point * 2 + 3)
        order_qty = 3 + h(seed, idx, f"oq{j}") % 12
        status = "reorder" if on_hand <= reorder_point else "ok"
        items.append({
            "part_name": PARTS[pi],
            "on_hand": on_hand,
            "reorder_point": reorder_point,
            "order_qty": order_qty,
            "status": status,
        })
    # Build the ledger document text.
    lines = [f"Stock ledger extract - {plant}"]
    style = h(seed, idx, "style") % 3
    for k, it in enumerate(items):
        oh = it["on_hand"]
        ohs = f"{oh}"
        rp = it["reorder_point"]
        oq = it["order_qty"]
        if it["status"] == "reorder":
            cue = ["below reorder", "reorder now", "at or below"][h(seed, idx, f"cue{k}") % 3]
            tail = f"status: {cue}"
        else:
            cue = ["sufficient", "above reorder"][h(seed, idx, f"cue{k}") % 2]
            tail = f"status: {cue}"
        if style == 0:
            lines.append(f"{it['part_name']}: on hand {ohs}, reorder point {rp}, standard order qty {oq}, {tail}")
        elif style == 1:
            lines.append(f"{it['part_name']} | qty on hand {ohs} | reorder pt {rp} | std order {oq} | {tail}")
        else:
            lines.append(f"Item {k + 1}: {it['part_name']} - {ohs} units on hand against a threshold of {rp}; order in lots of {oq}; {tail}")
    if style == 2:
        lines.append("Reorder decisions use the threshold as the at-or-below limit.")
    text = "\n".join(lines)
    facts = {"plant_name": plant, "items": items}
    return {
        "id": f"d-s{seed}-t1426-{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = []
    for i in range(a.per_task):
        row = make_row(a.seed, 1426, i)
        out.append(json.dumps(row, ensure_ascii=False))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
