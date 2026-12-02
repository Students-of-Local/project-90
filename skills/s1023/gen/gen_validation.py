import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1023

CUSTOMERS = [
    "Cedar & Pine Co.",
    "Harbor Lane Supply",
    "M. Okafor Design Studio",
    "Northgate Facilities Group",
    "Willow Creek Bakery",
    "Atlas Tool & Die",
    "Blue Heron Clinic",
    "Redstone Property Mgmt",
    "Juniper Row Books",
    "Kestrel Manufacturing",
    "Lumen Office Works",
    "Marlow Street Deli",
]

ORDER_PREFIXES = ["ORD", "REQ", "PO", "WO", "RMA"]

DEPTS = {
    "merchandise": ["Merchandise Fulfillment", "Retail Operations", "Sales Order Desk"],
    "materials": ["Purchasing", "Inventory Control", "Materials Planning"],
}

CUES = {
    "merchandise": ["merchandise", "finished goods", "retail"],
    "materials": ["materials", "raw stock", "supplies"],
}

ITEMS = [
    ("A-12 gasket", 4.25),
    ("Bolt kit, zinc", 7.80),
    ("Cedar panel 2x4", 3.15),
    ("Diluent, 5 gal", 28.50),
    ("E-stop switch", 19.95),
    ("Filter cartridge", 12.40),
    ("Grommet, rubber", 0.85),
    ("Hex nut M8", 0.35),
    ("Insulation roll", 42.00),
    ("Junction box", 6.75),
    ("Kraft tape, 2 in", 2.10),
    ("Label roll, 4 in", 9.60),
    ("Mop head, cotton", 5.25),
    ("Nozzle, brass", 11.30),
    ("O-ring, nitrile", 1.15),
    ("Pallet wrap", 16.80),
    ("Quick clamp", 8.45),
    ("Rivet, steel", 0.55),
    ("Sealant, clear", 6.20),
    ("Tarp, 10x12", 23.75),
]

def digest(seed, n, tag="", length=64):
    out = b""
    i = 0
    while len(out) < length:
        out += hashlib.sha256(f"{seed}-{n}-{tag}-{i}".encode()).digest()
        i += 1
    return out[:length]

def pick(seq, d, off):
    return seq[d[off] % len(seq)]

def price_text(price, style):
    if style == 0:
        return f"{price:,.2f}"
    if style == 1:
        return f"${price:,.2f}"
    if style == 2:
        return f"{price:,.2f} dollars"
    return f"USD {price:,.2f}"

def render_lines(lines, style):
    rows = []
    for i, (desc, qty, price) in enumerate(lines, 1):
        rows.append(f"{i}. {desc} | {qty} units | {price_text(price, style)}")
    return "\n".join(rows)

def render_tab_lines(lines):
    rows = []
    for i, (desc, qty, price) in enumerate(lines, 1):
        rows.append(f"{i}\t{desc}\t{qty}\t{price_text(price, 1)}")
    return "\n".join(rows)

def make_lines(d):
    lines = []
    used = set()
    count = 1 + d[6] % 4
    for i in range(count):
        off = 10 + i * 8
        idx = int.from_bytes(d[off:off + 2], "big") % len(ITEMS)
        tries = 0
        while ITEMS[idx][0] in used and tries < len(ITEMS):
            idx = (idx + 1) % len(ITEMS)
            tries += 1
        desc, base = ITEMS[idx]
        used.add(desc)
        qty = 1 + int.from_bytes(d[off + 2:off + 4], "big") % 500
        base_cents = int(round(base * 100))
        var = int.from_bytes(d[off + 4:off + 6], "big") % 2001 - 1000
        cents = max(1, base_cents + var)
        lines.append((desc, qty, cents / 100.0))
    return lines

def build_input(n, customer, order_ref, category, cue, dept, lines, seed):
    d = digest(seed, n, "layout", 16)
    style = d[0] % 4
    body = render_lines(lines, style)
    tabbody = render_tab_lines(lines)
    t = n % 10
    if t == 0:
        return (f"{customer}\nINTERNAL REQUISITION\nRef: {order_ref}\n"
                f"To: {dept}, to be filled.\n\n"
                f"The {dept} desk is asked to fill this request for {cue}. "
                f"Customer contact is {customer}.\n\n{body}\n\n"
                f"Please route the completed order back to the front desk.")
    if t == 1:
        return (f"From: {customer}\nSubject: Order {order_ref} for {cue}\nTo: {dept}\n\n"
                f"Front desk received a request from {customer}. Please send it to {dept} "
                f"to be filled. The request covers {cue}.\n\n{body}\n\nThanks,\nReception")
    if t == 2:
        return (f"FAX COVER SHEET\nAccount: {customer}\nOrder reference: {order_ref}\n"
                f"Deliver to: {dept}\n\n{customer} asks that this order for {cue} be sent "
                f"to {dept} for filling.\n\n{body}\n\nPages: 1")
    if t == 3:
        return (f"PURCHASE ORDER {order_ref}\nCustomer: {customer}\nShip to: {dept}\n\n"
                f"The {customer} order is for {cue}. Please fill it and return it to the "
                f"front office.\n\n{body}\n\nAuthorized by reception.")
    if t == 4:
        return (f"FRONT DESK ORDER LOG\nEntry {order_ref}\nAccount {customer}\n\n"
                f"{customer} requested {cue}. Route this to {dept} to be filled.\n\n"
                f"line\tdescription\tqty\tunit_price\n{tabbody}\n\nLogged at reception.")
    if t == 5:
        return (f"TO: {dept}\nFROM: {customer}\nRE: {order_ref}\n\n"
                f"The front desk is sending this {cue} request to {dept} to be filled. "
                f"Customer: {customer}.\n\n{body}\n\nPlease confirm receipt.")
    if t == 6:
        return (f"DELIVERY/ORDER LOG\nEntry {order_ref}\nAccount: {customer}\n\n"
                f"The front desk logged {order_ref} for {customer}; the request is for "
                f"{cue} and should go to {dept} to be filled.\n\n{body}\n\nLogged at reception.")
    if t == 7:
        return (f"{customer} stopped by the front desk.\nOrder ref {order_ref}.\n"
                f"They need {cue}. Send this to {dept} to be filled.\n\n{body}\n\n— reception")
    if t == 8:
        return (f"PACKING SLIP REQUEST\nOrder {order_ref}\nCustomer {customer}\n"
                f"Requested stock: {cue}\nForward to {dept} for filling.\n\n{body}\n\n"
                f"Front desk copy.")
    return (f"{order_ref} | {customer}\n\n{customer} requests {cue}. Route to {dept} "
            f"to be filled.\n\n{body}\n\nEnd of request.")

def make_id(seed, n):
    h = hashlib.sha256(f"{seed}-id-{n}".encode()).hexdigest()[:16]
    return "v-" + h

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    n_rows = args.per_task
    for n in range(n_rows):
        d = digest(args.seed, n, "row", 64)
        category = "merchandise" if n % 2 == 0 else "materials"
        customer = pick(CUSTOMERS, d, 7)
        prefix = pick(ORDER_PREFIXES, d, 1)
        num = 1000 + n * 137 + int.from_bytes(d[2:6], "big") % 100
        order_ref = f"{prefix}-{num}"
        cue = pick(CUES[category], d, 8)
        dept = pick(DEPTS[category], d, 9)
        lines = make_lines(d)
        input_text = build_input(n, customer, order_ref, category, cue, dept, lines, args.seed)
        facts = {
            "customer": customer,
            "order_ref": order_ref,
            "lines": [
                {"description": desc, "quantity": qty, "unit_price": price}
                for desc, qty, price in lines
            ],
            "category": category,
        }
        row = {
            "id": make_id(args.seed, n),
            "sample_no": SAMPLE_NO,
            "input": input_text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    main()
