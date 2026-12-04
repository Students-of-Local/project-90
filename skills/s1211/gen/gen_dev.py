import argparse
import hashlib
import json
import sys

PREFIXES = ["PO-", "PO", "ORD-", "WO-"]
TYPES = [
    ("Postcard", ["4 x 6 in", "5 x 7 in", "6 x 9 in"]),
    ("Trifold Brochure", ["8.5 x 11 in", "8.5 x 14 in"]),
    ("Flyer", ["8.5 x 11 in", "5.5 x 8.5 in"]),
    ("Letter Insert", ["8.5 x 11 in", "7 x 10 in"]),
    ("Envelope", ["4.125 x 9.5 in", "6 x 9 in"]),
    ("Catalog", ["8.5 x 11 in", "9 x 12 in"]),
    ("Booklet", ["5.5 x 8.5 in", "6 x 9 in"]),
    ("Label Sheet", ["8.5 x 11 in", "4 x 6 in"]),
]

FORMATS = ["register", "prose", "packet"]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def build(seed, n):
    order_num = 10000 + h(seed, n, 0) % 89999
    prefix = PREFIXES[h(seed, n, 1) % len(PREFIXES)]
    order_id = f"{prefix}{order_num}"
    count = 1 + h(seed, n, 2) % 3
    items = []
    used = set()
    for k in range(count):
        t_idx = h(seed, n, 10 + k) % len(TYPES)
        while t_idx in used and len(used) < len(TYPES):
            t_idx = (t_idx + 1) % len(TYPES)
        used.add(t_idx)
        name, sizes = TYPES[t_idx]
        size = sizes[h(seed, n, 20 + k) % len(sizes)]
        items.append({"item_type": name, "item_size": size})
    fmt = FORMATS[h(seed, n, 3) % len(FORMATS)]
    qty = [500 + (h(seed, n, 30 + k) % 9500) for k in range(count)]
    lines = []
    if fmt == "register":
        lines.append(f"Production Order {order_id}")
        lines.append("Line | Item | Size | Qty")
        for k, it in enumerate(items):
            lines.append(f"{k+1} | {it['item_type']} | {it['item_size']} | {qty[k]}")
        text = "\n".join(lines)
    elif fmt == "prose":
        parts = []
        for k, it in enumerate(items):
            parts.append(f"{it['item_type']} printed at {it['item_size']}, quantity {qty[k]}")
        text = f"Order {order_id} covers " + "; ".join(parts) + ". Schedule for mailing next week."
    else:
        text = f"Packet for {order_id}\nSpec sheet:\n"
        for k, it in enumerate(items):
            text += f"- {it['item_type']}: trim {it['item_size']}, run {qty[k]}\n"
        text += "Please confirm before the press run."
    facts = {"order_id": order_id, "items": items}
    return {"id": f"d-s{seed}-t1211-{n:02d}", "sample_no": 1211, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
