import argparse
import hashlib
import json
import sys

TASK_STATEMENT = "Maintain parts inventories and order any additional parts needed for repairs."
SAMPLE_NO = 1318
N_DEFAULT = 10

PART_NAMES = [
    "Drum Unit", "Fuser Film", "Toner Cartridge", "Pickup Roller", "Feed Belt",
    "Power Supply Board", "Laser Scanner Mirror", "Cooling Fan", "Control Panel Membrane",
    "Card Reader Head", "Cash Cassette Latch", "Receipt Printer Gear", "Paper Sensor",
    "Thermal Head", "Stepper Motor", "Ribbon Cartridge", "Glass Platen", "Hinge Assembly",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def build_case(seed, n):
    num_parts = 2 + h(seed, n, "np") % 3
    names = []
    k = 0
    while len(names) < num_parts:
        cand = PART_NAMES[(h(seed, n, f"name{k}") % len(PART_NAMES))]
        if cand not in names:
            names.append(cand)
        k += 1
    parts = []
    for i, name in enumerate(names):
        opening = h(seed, n, f"op{i}") % 15
        received = h(seed, n, f"rc{i}") % 8
        consumed = h(seed, n, f"cs{i}") % 14
        threshold = 1 + h(seed, n, f"th{i}") % 6
        reorder_qty = 2 + h(seed, n, f"rq{i}") % 9
        price_cents = 300 + h(seed, n, f"pr{i}") % 9000
        parts.append({
            "part_name": name,
            "opening_stock": opening,
            "received": received,
            "consumed": consumed,
            "reorder_threshold": threshold,
            "reorder_qty": reorder_qty,
            "unit_price": round(price_cents / 100.0, 2),
        })
    return parts


def render(parts, seed, n):
    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append("Parts ledger, current period.")
        for p in parts:
            lines.append(
                f"{p['part_name']}: opening stock {p['opening_stock']}, received {p['received']}, "
                f"consumed by repairs {p['consumed']}, reorder when on hand is at or below "
                f"{p['reorder_threshold']}, standard order {p['reorder_qty']} units, "
                f"unit price ${p['unit_price']:.2f}."
            )
    elif style == 1:
        lines.append("Stock register extract (qty columns):")
        for p in parts:
            lines.append(
                f"- {p['part_name']} | open {p['opening_stock']} | rcvd {p['received']} | "
                f"used {p['consumed']} | reorder point {p['reorder_threshold']} | "
                f"order lot {p['reorder_qty']} | price {p['unit_price']:.2f} USD"
            )
    else:
        lines.append("Shop parts log for the period, as the ledger clerk recorded it.")
        for p in parts:
            lines.append(
                f"{p['part_name']} started the period with {p['opening_stock']} on the shelf; "
                f"{p['received']} came in and {p['consumed']} went out to repair jobs. "
                f"Re-stock trigger is {p['reorder_threshold']}, normal order size {p['reorder_qty']}, "
                f"each costs {p['unit_price']:.2f} dollars."
            )
    return "\n".join(lines)


def generate(seed, per_task):
    rows = []
    for n in range(per_task):
        parts = build_case(seed, n)
        text = render(parts, seed, n)
        rows.append({
            "id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": {"parts": parts},
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, default=N_DEFAULT)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
