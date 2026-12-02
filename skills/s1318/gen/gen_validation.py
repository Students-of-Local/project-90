import argparse
import hashlib
import json
import sys

NAMES = [
    "Drive Belt, 42 in",
    "Relay, 24 V",
    "Power Supply, 12 V",
    "Fan, 80 mm",
    "Fuse, 5 A",
    "Door Sensor",
    "Motor, 1/4 HP",
    "Cable, 6 ft",
    "Filter, 20 in",
    "Bearing, 6205",
    "Switch, Toggle",
    "Heater, 120 V",
]

def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()

def fmt_int(x):
    return f"{x:,}"

def price_text(cents, dollar=True):
    s = f"{cents // 100}.{cents % 100:02d}"
    return ("$" if dollar else "") + s

def make_parts(seed, n):
    d = digest(seed, n)
    count = 2 + d[0] % 3
    parts = []
    used = set()
    off = 1
    for _ in range(count):
        ni = d[off % 32] % len(NAMES)
        off += 1
        name = NAMES[ni]
        while name in used:
            ni = (ni + 1) % len(NAMES)
            name = NAMES[ni]
        used.add(name)
        opening = d[off % 32] % 45
        off += 1
        received = d[off % 32] % 18
        off += 1
        consumed = d[off % 32] % (opening + received + 1)
        off += 1
        threshold = d[off % 32] % 14
        off += 1
        reorder_qty = 5 + d[off % 32] % 25
        off += 1
        cents = 100 + (d[off % 32] * 37 + d[(off + 1) % 32] * 11) % 9000
        off += 2
        parts.append({
            "part_name": name,
            "opening_stock": opening,
            "received": received,
            "consumed": consumed,
            "reorder_threshold": threshold,
            "reorder_qty": reorder_qty,
            "unit_price": cents / 100.0,
        })
    on_hand = parts[0]["opening_stock"] + parts[0]["received"] - parts[0]["consumed"]
    if on_hand > parts[0]["reorder_threshold"]:
        parts[0]["reorder_threshold"] = on_hand + (d[7] % 4)
    return parts

def cents_of(p):
    return int(round(p["unit_price"] * 100))

def render0(parts, n):
    lines = [
        "PARTS INVENTORY AND REQUISITION WORKSHEET",
        f"Document ref: 1318-{n:02d}",
        "Location: Bay 3 Service Center",
        "Period: 2025-03-01 to 2025-03-31",
        "Prepared by: Maintenance Desk",
        "",
        "| Part | Opening | Received | Consumed | Reorder at | Order qty | Unit price |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for p in parts:
        lines.append(
            f"| {p['part_name']} | {fmt_int(p['opening_stock'])} | {fmt_int(p['received'])} | "
            f"{fmt_int(p['consumed'])} | {fmt_int(p['reorder_threshold'])} | "
            f"{fmt_int(p['reorder_qty'])} | {price_text(cents_of(p))} |"
        )
    lines += ["", "Notes: Opening counts are start-of-period; receipts and consumption are logged from repair orders."]
    return "\n".join(lines)

def render1(parts, n):
    lines = [
        f"parts_register,period=2025-04,location=North Annex,ref=1318-{n:02d}",
        "part_name,opening_stock,received,consumed,reorder_threshold,reorder_qty,unit_price",
    ]
    for p in parts:
        name = p["part_name"]
        if "," in name or '"' in name:
            name = '"' + name.replace('"', '""') + '"'
        lines.append(
            f"{name},{p['opening_stock']},{p['received']},{p['consumed']},"
            f"{p['reorder_threshold']},{p['reorder_qty']},{p['unit_price']:.2f}"
        )
    return "\n".join(lines)

def render2(parts, n):
    lines = [
        "SERVICE PARTS PACKET - WEEK 14",
        "Shop: Riverside Repair",
        f"Packet ref: 1318-{n:02d}",
        "For each stocked part, the ledger line reads:",
    ]
    for p in parts:
        lines += [
            "",
            f"Part: {p['part_name']}",
            f"Opening stock: {fmt_int(p['opening_stock'])}",
            f"Received: {fmt_int(p['received'])}",
            f"Consumed: {fmt_int(p['consumed'])}",
            f"Reorder threshold: {fmt_int(p['reorder_threshold'])}",
            f"Reorder quantity: {fmt_int(p['reorder_qty'])}",
            f"Unit price: {price_text(cents_of(p))}",
        ]
    return "\n".join(lines)

def render3(parts, n):
    lines = [
        "INVENTORY CONTROL SHEET",
        f"Ref: 1318-{n:02d}",
        "Unit price | Part | Order qty | Opening | Reorder at | Received | Consumed",
    ]
    for p in parts:
        lines.append(
            f"{price_text(cents_of(p))} | {p['part_name']} | {fmt_int(p['reorder_qty'])} | "
            f"{fmt_int(p['opening_stock'])} | {fmt_int(p['reorder_threshold'])} | "
            f"{fmt_int(p['received'])} | {fmt_int(p['consumed'])}"
        )
    return "\n".join(lines)

def render4(parts, n):
    lines = [
        "PURCHASING/INVENTORY REGISTER",
        f"Ref: IR-2025-05-{n:02d}",
        "Line items below are from the repair parts crib.",
    ]
    for i, p in enumerate(parts, 1):
        lines += [
            f"Line {i} - {p['part_name']}",
            f"  on hand at start: {fmt_int(p['opening_stock'])}",
            f"  received this period: {fmt_int(p['received'])}",
            f"  used in repairs: {fmt_int(p['consumed'])}",
            f"  reorder when at or below: {fmt_int(p['reorder_threshold'])}",
            f"  standard order: {fmt_int(p['reorder_qty'])}",
            f"  price each: {price_text(cents_of(p))}",
        ]
    return "\n".join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    renderers = [render0, render1, render2, render3, render4]
    for n in range(args.per_task):
        d = digest(args.seed, n)
        parts = make_parts(args.seed, n)
        t = (n + d[0]) % len(renderers)
        text = renderers[t](parts, n)
        row = {
            "id": f"v-1318-{n:02d}",
            "sample_no": 1318,
            "input": text,
            "facts": {"parts": parts},
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    main()
