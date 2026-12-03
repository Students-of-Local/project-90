import argparse
import hashlib
import json

SHOPS = ["Ridgeline Cycle Works", "Maple Street Bikes", "Northgate Wheelhouse", "Canal Bend Repair", "Summit Gear Shop"]
SUPPLIERS = ["Harbor Supply Co", "Valley Parts Inc", "Iron Hub Distributors", "Crescent Wholesale", "Pioneer Cycle Supply"]
PARTS = [
    "700c rear wheel 32H", "700c front wheel 36H", "brake pad set road", "brake pad set mtb",
    "derailleur cable 1.2m", "shift cable housing 5mm", "bottom bracket 68mm", "chain 9-speed",
    "tube 26x1.95 presta", "tire 700x28c", "handlebar tape cork", "pedal set alloy",
]
STATUS_CUES = {
    "order": ["in stock", "order"],
    "backorder": ["backorder", "back-ordered"],
    "discontinued": ["discontinued", "no longer stocked"],
}
STATUSES = ["order", "backorder", "discontinued"]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def money(c):
    return f"{c // 100}.{c % 100:02d}"


def build(seed, n):
    shop = SHOPS[h(seed, n, "shop") % len(SHOPS)]
    supplier = SUPPLIERS[h(seed, n, "sup") % len(SUPPLIERS)]
    month = 1 + h(seed, n, "mo") % 12
    day = 1 + h(seed, n, "dy") % 28
    order_date = f"2026-{month:02d}-{day:02d}"
    nlines = 2 + h(seed, n, "nl") % 3
    lines = []
    used = set()
    for i in range(nlines):
        p = PARTS[h(seed, n, f"p{i}") % len(PARTS)]
        while p in used:
            p = PARTS[(PARTS.index(p) + 1) % len(PARTS)]
        used.add(p)
        qty = 1 + h(seed, n, f"q{i}") % 9
        cents = 150 + h(seed, n, f"c{i}") % 9000
        st = STATUSES[h(seed, n, f"s{i}") % 3]
        lines.append({"part_name": p, "quantity": qty, "unit_price": round(cents / 100, 2),
                      "status": st, "cents": cents})
    style = h(seed, n, "style") % 3
    cue_pick = lambda st: STATUS_CUES[st][h(seed, n, "cue" + st) % len(STATUS_CUES[st])]
    if style == 0:
        rows = [f"Order request - {shop} to {supplier}, dated {order_date}."]
        for ln in lines:
            rows.append(f"  {ln['part_name']} | qty {ln['quantity']} | ${money(ln['cents'])} each | {cue_pick(ln['status'])}")
        rows.append("Please place the order for the lines above.")
        text = "\n".join(rows)
    elif style == 1:
        parts = []
        for ln in lines:
            parts.append(f"{ln['quantity']} x {ln['part_name']} at ${money(ln['cents'])} ({cue_pick(ln['status'])})")
        text = f"On {order_date} {shop} asks {supplier} for: " + "; ".join(parts) + "."
    else:
        text = (f"Packet from {shop}, written {order_date}.\nSupplier: {supplier}\n"
                + "\n".join(f"Item {k + 1}: {ln['part_name']}, quantity {ln['quantity']}, unit price {money(ln['cents'])}, state {cue_pick(ln['status'])}."
                            for k, ln in enumerate(lines)))
    facts = {"shop": shop, "supplier": supplier, "order_date": order_date,
             "lines": [{k: v for k, v in ln.items() if k != "cents"} for ln in lines]}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t1348-{n:02d}", "sample_no": 1348, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
