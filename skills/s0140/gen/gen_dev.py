import argparse
import hashlib
import json
import sys

PRODUCTS = ["corn", "soybeans", "wheat", "oats", "barley", "sorghum"]
CUES = {
    "corn": ["corn", "yellow corn", "maize"],
    "soybeans": ["soybeans", "soy", "soya"],
    "wheat": ["wheat", "HRW wheat", "SRW wheat"],
    "oats": ["oats", "feed oats"],
    "barley": ["barley", "malting barley"],
    "sorghum": ["sorghum", "milo"],
}
STATUS_CUES = {
    "confirmed": ["confirmed", "firm order", "released"],
    "cancelled": ["cancelled", "canceled", "void"],
    "quote": ["quote", "inquiry", "not yet firm"],
}
CUSTOMERS = ["Harbor Supply Co", "Delta Feed Mill", "Prairie Foods", "Riverbend Milling Inc", "Cedar Creek Dairy", "Oakridge Grain LLC", "Summit Farm Co"]
PREFIXES = ["PO-", "A-", "ORD-", "SO-"]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seq, seed, n, k):
    return seq[h(seed, n, k) % len(seq)]


def fmt_num(v, style):
    return f"{v:,}" if style else str(v)


def build(seed, n):
    num_orders = 3 + h(seed, n, 1) % 4
    orders = []
    for i in range(num_orders):
        prod = pick(PRODUCTS, seed, n, 10 + i)
        status = pick(["confirmed", "cancelled", "quote"], seed, n, 20 + i)
        qty = 500 + (h(seed, n, 30 + i) % 40) * 250
        orders.append({
            "order_no": pick(PREFIXES, seed, n, 40 + i) + str(1000 + h(seed, n, 50 + i) % 8000),
            "customer": pick(CUSTOMERS, seed, n, 60 + i),
            "product": prod,
            "quantity": qty,
            "status": status,
        })
    inv_prods = []
    for p in orders:
        if p["product"] not in inv_prods:
            inv_prods.append(p["product"])
    extra = pick(PRODUCTS, seed, n, 70)
    if extra not in inv_prods:
        inv_prods.append(extra)
    inventory = []
    for j, p in enumerate(inv_prods):
        inventory.append({
            "product": p,
            "on_hand": 200 + (h(seed, n, 80 + j) % 60) * 300,
            "inbound": (h(seed, n, 90 + j) % 4) * 1000,
        })
    return orders, inventory


def render(seed, n, orders, inventory):
    style = h(seed, n, 100) % 2 == 0
    layout = h(seed, n, 101) % 3
    lines = []
    if layout == 0:
        lines.append("Order log:")
        for o in orders:
            cue = pick(CUES[o["product"]], seed, n, 110 + len(lines))
            scue = pick(STATUS_CUES[o["status"]], seed, n, 120 + len(lines))
            lines.append(f"{o['order_no']} | {o['customer']} | {cue} | qty {fmt_num(o['quantity'], style)} | {scue}")
        lines.append("Stock sheet:")
        for s in inventory:
            cue = pick(CUES[s["product"]], seed, n, 130 + len(lines))
            lines.append(f"{cue}: on hand {fmt_num(s['on_hand'], style)}, inbound {fmt_num(s['inbound'], style)}")
    elif layout == 1:
        for o in orders:
            cue = pick(CUES[o["product"]], seed, n, 110 + len(lines))
            scue = pick(STATUS_CUES[o["status"]], seed, n, 120 + len(lines))
            lines.append(f"Order {o['order_no']} from {o['customer']} asks for {fmt_num(o['quantity'], style)} bushels of {cue}; status {scue}.")
        for s in inventory:
            cue = pick(CUES[s["product"]], seed, n, 130 + len(lines))
            lines.append(f"We hold {fmt_num(s['on_hand'], style)} bushels of {cue} in storage with {fmt_num(s['inbound'], style)} inbound.")
    else:
        lines.append("Packet A - customer orders")
        for o in orders:
            cue = pick(CUES[o["product"]], seed, n, 110 + len(lines))
            scue = pick(STATUS_CUES[o["status"]], seed, n, 120 + len(lines))
            lines.append(f"{o['order_no']}; {cue}; {fmt_num(o['quantity'], style)}; {o['customer']}; {scue}")
        lines.append("Packet B - stock")
        for s in inventory:
            cue = pick(CUES[s["product"]], seed, n, 130 + len(lines))
            lines.append(f"{cue} on-hand={fmt_num(s['on_hand'], style)} inbound={fmt_num(s['inbound'], style)}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        orders, inventory = build(a.seed, n)
        text = ("Here is our order log and stock sheet for grain. "
                "Go through the orders and work out what we must buy.\n" + render(a.seed, n, orders, inventory))
        row = {
            "id": f"d-s{a.seed}-t140-{n:02d}",
            "sample_no": 140,
            "input": text,
            "facts": {"orders": orders, "inventory": inventory},
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
