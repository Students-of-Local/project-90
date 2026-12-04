#!/usr/bin/env python3
"""Development case generator for family s0140.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No expected key. Deterministic per seed.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 140

PRODUCTS = [
    ("Yellow Corn", "bushels"),
    ("Hard Red Wheat", "bushels"),
    ("Soybeans", "bushels"),
    ("Navel Oranges", "cartons"),
    ("Russet Potatoes", "sacks"),
    ("Alfalfa Hay", "bales"),
    ("Barley", "bushels"),
    ("White Rice", "sacks"),
]

CUSTOMERS = [
    "Delta Feed Mill", "Ridge Dairy", "Lakeview Bakery", "Sunrise Grocers",
    "Corner Market", "Harbor Co-op", "Pine Valley Farms", "Northfield Mill",
]

STATUS_CUES = {
    "confirmed": ["confirmed", "firm", "booked"],
    "cancelled": ["cancelled", "canceled", "void"],
    "on_hold": ["on hold", "hold", "held"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, style):
    # style 0: plain digits, style 1: thousands commas
    if style == 1 and v >= 1000:
        return f"{v:,}"
    return str(v)


def build_case(seed, n):
    # choose products
    nprod = 2 + h(seed, n, "np") % 3  # 2..4
    start = h(seed, n, "pstart") % len(PRODUCTS)
    chosen = [PRODUCTS[(start + i) % len(PRODUCTS)] for i in range(nprod)]
    products = []
    for idx, (name, unit) in enumerate(chosen):
        on_hand = (h(seed, n, f"oh{idx}") % 40 + 1) * 250
        if h(seed, n, f"zero{idx}") % 7 == 0:
            on_hand = 0
        products.append({"name": name, "unit": unit, "on_hand": on_hand})

    # orders
    norders = 3 + h(seed, n, "no") % 4  # 3..6
    orders = []
    for j in range(norders):
        prod = products[h(seed, n, f"op{j}") % len(products)]
        qty = (h(seed, n, f"oq{j}") % 30 + 1) * 250
        status_keys = ["confirmed", "confirmed", "cancelled", "on_hold"]
        status = status_keys[h(seed, n, f"os{j}") % len(status_keys)]
        cust = pick(CUSTOMERS, seed, n, f"oc{j}")
        order_no = f"PO-{2100 + (h(seed, n, f'on{j}') % 800)}"
        orders.append({
            "order_no": order_no,
            "customer": cust,
            "product": prod["name"],
            "quantity": qty,
            "status": status,
        })
    # ensure at least one confirmed order
    if not any(o["status"] == "confirmed" for o in orders):
        orders[0]["status"] = "confirmed"
    # de-duplicate order numbers
    seen = set()
    for k, o in enumerate(orders):
        base = o["order_no"]
        while o["order_no"] in seen:
            o["order_no"] = f"{base}{k}"
        seen.add(o["order_no"])

    facts = {"products": products, "orders": orders}
    return facts


def cue_for(status, n, seed, j):
    cues = STATUS_CUES[status]
    return cues[h(seed, n, f"cue{j}") % len(cues)]


def render(facts, seed, n):
    layout = h(seed, n, "layout") % 3
    style = h(seed, n, "style") % 2
    prods = facts["products"]
    ords = facts["orders"]
    lines = []

    if layout == 0:
        # register / table style
        lines.append("STOCK SHEET (Farm Products)")
        lines.append("Item | On hand | Unit")
        for p in prods:
            lines.append(f"{p['name']} | {fmt_num(p['on_hand'], style)} | {p['unit']}")
        lines.append("")
        lines.append("CUSTOMER ORDER LIST")
        lines.append("Order | Customer | Product | Qty | Status")
        for j, o in enumerate(ords):
            cue = cue_for(o["status"], n, seed, j)
            lines.append(
                f"{o['order_no']} | {o['customer']} | {o['product']} | "
                f"{fmt_num(o['quantity'], style)} | {cue}"
            )
    elif layout == 1:
        # running prose
        parts = ["Stock on hand this week: "]
        stock_bits = []
        for p in prods:
            stock_bits.append(
                f"{p['name']} {fmt_num(p['on_hand'], style)} {p['unit']}"
            )
        parts.append("; ".join(stock_bits) + ".")
        lines.append(" ".join(parts))
        lines.append("Orders received this week:")
        for j, o in enumerate(ords):
            cue = cue_for(o["status"], n, seed, j)
            lines.append(
                f"{o['customer']} placed order {o['order_no']} for "
                f"{fmt_num(o['quantity'], style)} of {o['product']}, status {cue}."
            )
    else:
        # packet of short documents
        lines.append("Doc 1 - Inventory count")
        for p in prods:
            lines.append(
                f"Product: {p['name']}; qty on hand {fmt_num(p['on_hand'], style)} {p['unit']}"
            )
        lines.append("")
        lines.append("Doc 2 - Order tickets")
        for j, o in enumerate(ords):
            cue = cue_for(o["status"], n, seed, j)
            lines.append(
                f"Ticket {o['order_no']} ({o['customer']}): {o['product']}, "
                f"quantity {fmt_num(o['quantity'], style)}, {cue}"
            )
    return "\n".join(lines)


def validate(facts):
    for p in facts["products"]:
        assert p["name"].strip() and p["unit"].strip()
        assert isinstance(p["on_hand"], int)
    for o in facts["orders"]:
        assert o["order_no"].strip() and o["customer"].strip()
        assert o["status"] in STATUS_CUES
        assert isinstance(o["quantity"], int)


def generate(seed, per_task):
    rows = []
    seen_inputs = set()
    for n in range(per_task):
        facts = build_case(seed, n)
        validate(facts)
        text = render(facts, seed, n)
        key = " ".join(text.lower().split())
        if key in seen_inputs:
            # perturb the seed salt deterministically until unique
            k = 1
            while key in seen_inputs:
                facts = build_case(seed, n + 1000 * k)
                validate(facts)
                text = render(facts, seed, n)
                key = " ".join(text.lower().split())
                k += 1
        seen_inputs.add(key)
        rows.append({
            "id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
