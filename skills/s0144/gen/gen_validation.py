"""Blind validation cases for online-merchant e-mail confirmation, family s0144."""

import argparse
import datetime
import decimal
import hashlib
import json
import sys


SAMPLE_NO = 144

FIRSTS = [
    "Maren", "Edwin", "Priya", "Jonah", "Helen", "Carter", "Naomi", "Felix",
    "Ruth", "Owen", "Lila", "Hugo", "Adele", "Marcus", "Celia", "Patrick",
    "Irene", "Simon", "Greta", "Nolan",
]
LASTS = [
    "Bramley", "Okoye", "Vass", "Hartnett", "Quill", "Dunbar", "Solano",
    "Pritchard", "Keene", "Moreau", "Ashford", "Lang", "Ibarra", "Crowe",
    "Hale", "Novak", "Ellison", "Cho", "Darby",
]
CITIES = [
    "Redcliff", "Hartsford", "Pellam", "Brindle", "Ostermere", "Caldwick",
    "Merrowby", "Queenswell", "Ashcombe", "Lowford", "Bexham", "Dornhill",
    "High Merrow", "North Sable", "West Calder",
]
CARRIERS = [
    ("Harborline Freight", "HF"),
    ("Cedar Route", "CR"),
    ("Lantern Parcel", "LP"),
    ("Millrace Logistics", "ML"),
    ("Brightwharf Cartage", "BW"),
    ("Copperline Haul", "CH"),
    ("Sable Post", "SP"),
    ("Wren Delivery", "WD"),
    ("Fieldstone Freight", "FF"),
    ("Kestrel Parcel", "KP"),
]
PRODUCTS = [
    ("Maple Cutting Board", 4200),
    ("Linen Apron", 2800),
    ("Stoneware Bowl", 1625),
    ("Wool Throw", 6400),
    ("Brass Desk Lamp", 8900),
    ("Pocket Notebook", 975),
    ("Canvas Tote", 1800),
    ("Oak Spoon Set", 2250),
    ("Glass Carafe", 3100),
    ("Merino Socks", 1475),
    ("Maple Salad Servers", 2675),
    ("Enamel Camp Plate", 1225),
    ("Cotton Sheet Set", 7200),
    ("Beeswax Candle Pair", 1575),
    ("Cast Iron Trivet", 1925),
    ("Slate Cheese Board", 3450),
    ("Heather Scarf", 3875),
    ("Riverstone Coasters", 1500),
    ("Tin Bread Box", 2750),
    ("Leather Key Fob", 875),
]
PAY_CUES = {
    "paid": ["paid in full", "payment captured", "payment received"],
    "partially_paid": ["partial payment", "partially paid"],
    "unpaid": ["payment pending", "unpaid"],
}
CUR_CUES = {
    "USD": ["USD", "US dollars"],
    "EUR": ["EUR", "euros"],
    "GBP": ["GBP", "pounds sterling"],
}
SHOPS = [
    ("Hearth and Harrow Goods", "Fourteen Mill Lane, Millward"),
    ("Westbench Outfitters", "Warehouse bench, Millward"),
    ("Dockside Home Supply", "Dock office, Millward"),
    ("Copper Kettle Market", "Till row, Millward"),
    ("Station Mercantile", "Desk folder, Millward"),
    ("Thread and Thimble", "Freight cage, Millward"),
    ("Woolroom Supply", "Order board, Millward"),
    ("Pond Street General", "File drawer, Millward"),
    ("Pantry Counter Co", "Driver gate, Millward"),
    ("Ridge Outdoor", "Fulfillment table, Millward"),
]
CLERKS = [
    "Ned Alvarez", "Ida Feldman", "Paul Okada", "Cora Bennett", "Seth Marlow",
    "Nina Cantor", "Leah Daley", "Hugh Archer", "Wes Harlow", "June Pimm",
]
HEADERS = [
    "HEARTH AND HARROW GOODS  COMMERCIAL INVOICE",
    "WESTBENCH OUTFITTERS  PACKING SLIP",
    "DOCKSIDE HOME SUPPLY  NIGHT DOCK LOG",
    "COPPER KETTLE MARKET  REGISTER TAPE",
    "STATION MERCANTILE  INTERNAL MEMORANDUM",
    "THREAD AND THIMBLE  STRAIGHT BILL OF LADING",
    "WOOLROOM SUPPLY  ORDER BOARD EXTRACT",
    "POND STREET GENERAL  DRAWER SHEET",
    "PANTRY COUNTER CO  PICKUP MANIFEST",
    "RIDGE OUTDOOR  TWO CARD PACKET",
]
COLOR = [
    "Remit to the shop account on the seller block. Terms are pay on dispatch. The carton is sealed.",
    "Packed at the west bench. Void fill is kraft paper. The slip stays outside the carton.",
    "Evening shift closed the bay after the scan. The carton was sealed before tender.",
    "Keep this tape with the ship sticker. Do not ring the sale again.",
    "The memo stays in the shift folder once the note is sent. No phone follow-up.",
    "Shipper load and count. Freight is on the shop. The consignee is the buyer named here.",
    "Printed at closing from the live board. Later rows are other sales and are not on this page.",
    "The picker signed the sheet before it was filed. This page is the source for the buyer note.",
    "The driver leaves the page at the desk after the stop is loaded.",
    "Card A stays with the carton and card B stays with the till. Clip them before the note is sent.",
]
WORK_PAID = [
    "Deliver the e-mail confirmation of this completed transaction and of the shipment.",
    "Use this slip for the e-mail confirmation of the completed transaction and the shipment.",
    "The log stays open until the e-mail confirmation of the completed transaction and the shipment goes out.",
    "This tape is for the e-mail confirmation of the completed transaction and the shipment.",
    "Deliver the e-mail confirmation of the completed transaction and the shipment.",
    "The lading supports the e-mail confirmation of the completed transaction and the shipment.",
    "The board row is ready for the e-mail confirmation of the completed transaction and the shipment.",
    "Deliver the e-mail confirmation of the completed transaction and the shipment from this sheet.",
    "This stop still needs the e-mail confirmation of the completed transaction and the shipment.",
    "After the cards are clipped, deliver the e-mail confirmation of the completed transaction and the shipment.",
]
WORK_OPEN = [
    "Deliver the e-mail confirmation of this transaction and of the shipment.",
    "Use this slip for the e-mail confirmation of the transaction and the shipment.",
    "The log stays open until the e-mail confirmation of the transaction and the shipment goes out.",
    "This tape is for the e-mail confirmation of the transaction and the shipment.",
    "Deliver the e-mail confirmation of the transaction and the shipment.",
    "The lading supports the e-mail confirmation of the transaction and the shipment.",
    "The board row is ready for the e-mail confirmation of the transaction and the shipment.",
    "Deliver the e-mail confirmation of the transaction and the shipment from this sheet.",
    "This stop still needs the e-mail confirmation of the transaction and the shipment.",
    "After the cards are clipped, deliver the e-mail confirmation of the transaction and the shipment.",
]
PAY_PREFIX = [
    "Till notation:",
    "Ledger mark:",
    "Account line:",
    "Stamp:",
    "The account is marked",
    "Collection line:",
    "Grid note:",
    "Stamped",
    "Cashier stamp:",
    "Annotation:",
]
CUR_PREFIX = [
    "Figures are kept in",
    "Money unit",
    "Book currency",
    "Tender",
    "State the money as",
    "Charges are in",
    "Column currency",
    "The drawer records",
    "Rated in",
    "Denomination",
]
MONEY = [
    ("Merchandise", "Freight", "Tax", "Amount due"),
    ("Goods", "Carriage", "Tax", "Total charged"),
    ("Goods", "Carriage", "Tax", "Ticket total"),
    ("SUB", "FRT", "TAX", "TOT"),
    ("Merchandise sum", "Carriage", "Tax", "Amount due"),
    ("Merchandise", "Freight", "Tax", "Invoice total"),
    ("Subtotal", "Shipping", "Tax", "Order total"),
    ("Merchandise", "Shipping", "Tax", "Amount due"),
    ("Goods", "Carriage", "Tax", "Order total"),
    ("Goods", "Freight", "Tax", "Order total"),
]
PARTS = ["header", "color", "work", "buyer", "dates", "items", "money", "pay", "cur", "ship"]
ORDERS = [
    ["header", "color", "work", "buyer", "dates", "items", "money", "pay", "cur", "ship"],
    ["header", "items", "ship", "buyer", "dates", "money", "cur", "pay", "color", "work"],
    ["header", "work", "ship", "dates", "buyer", "items", "cur", "money", "pay", "color"],
    ["header", "buyer", "dates", "items", "money", "pay", "cur", "ship", "color", "work"],
    ["header", "work", "color", "buyer", "dates", "items", "ship", "money", "pay", "cur"],
    ["header", "ship", "dates", "buyer", "items", "money", "pay", "cur", "work", "color"],
    ["header", "color", "buyer", "dates", "items", "money", "ship", "cur", "pay", "work"],
    ["header", "buyer", "items", "dates", "ship", "money", "cur", "pay", "work", "color"],
    ["header", "ship", "buyer", "items", "dates", "money", "pay", "cur", "color", "work"],
    ["header", "work", "ship", "buyer", "items", "dates", "cur", "pay", "money", "color"],
]
SLUGS = (
    "partially_paid",
    "payment_status",
    "order_number",
    "unit_price",
    "customer_email",
    "customer_name",
    "tracking_number",
    "destination_city",
    "estimated_delivery",
    "order_total",
    "ship_date",
    "order_date",
)
DATE_REST = [
    "Order date {o}\nShip date {s}\nEstimated delivery {e}",
    "Purchased on {o}\nCollected by the carrier on {s}\nPromised arrival {e}",
    "Sale opened {o}\nPickup date {s}\nETA {e}",
    "Date ordered {o}\nHanded to the carrier on {s}\nDue to arrive {e}",
    "Placed on {o}\nDate shipped {s}\nETA {e}",
    "Order booked {o}\nShip date {s}\nEstimated delivery {e}",
    "Opened on {o}\nDate shipped {s}\nPromised arrival {e}",
    "Placed on {o}\nCarrier took it on {s}\nEstimated delivery {e}",
    "Date ordered {o}\nDate shipped {s}\nDue to arrive {e}",
    "Ordered on {o}\nLeft Millward on {s}\nETA {e}",
]
ORDER_HEAD = [
    "Order",
    "Sale",
    "Reference",
    "Ticket",
    "Our order",
    "Shipper order",
    "Board ref",
    "Order file",
    "Manifest ref",
    "Packet",
]


class Draw(object):
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def inte(self, mod):
        digest = hashlib.sha256(("{0}-{1}".format(self.seed, self.n)).encode()).digest()
        self.n += 1
        if mod <= 0:
            raise RuntimeError("bad modulus")
        return int.from_bytes(digest, "big") % mod

    def shuffle(self, options):
        items = list(options)
        for i in range(len(items) - 1, 0, -1):
            j = self.inte(i + 1)
            items[i], items[j] = items[j], items[i]
        return items


def assign_cycle(values, count, draw):
    if count <= 0:
        return []
    start = draw.inte(len(values))
    seq = [values[(start + i) % len(values)] for i in range(count)]
    return draw.shuffle(seq)


def assign_cues(values, cue_map, order, draw):
    cues = [None] * len(values)
    for value in order:
        idxs = [i for i, found in enumerate(values) if found == value]
        if not idxs:
            continue
        phrases = cue_map[value]
        shift = draw.inte(len(phrases))
        for k, i in enumerate(idxs):
            cues[i] = phrases[(shift + k) % len(phrases)]
    return cues


def assign_roles(n, draw):
    names = ["sameday", "freeship", "longhaul", "bulkqty", "singleqty"]
    seq = [None] * n
    if n <= 0:
        return seq
    idxs = draw.shuffle(list(range(n)))
    for k, name in enumerate(names):
        if k < n:
            seq[idxs[k]] = name
    return seq


def place_forced(pool, forced, n, pos):
    out = []
    for i in range(n):
        if i == pos:
            out.append(forced)
        else:
            src = i if i < pos else i - 1
            out.append(pool[src])
    return out


def extend_names(pool, n, tag):
    out = list(pool)
    alpha = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    i = 0
    while len(out) < n:
        out.append("{0} {1}{2}".format(pool[i % len(pool)], tag, alpha[i % 26]))
        i += 1
    return out


def money_parts(cents):
    negative = cents < 0
    mag = abs(cents)
    whole = mag // 100
    frac = mag % 100
    if frac == 0:
        number = whole
    else:
        number = float("{0}.{1:02d}".format(whole, frac))
    if negative:
        number = -number
    plain = json.dumps(number)
    if "e" in plain.lower():
        raise RuntimeError("sci")
    return number, plain


def format_order(style, n):
    if style == 0:
        return "ORD-{0}".format(n)
    if style == 1:
        return "WEB-{0}".format(n)
    if style == 2:
        return "SO-{0}".format(n)
    if style == 3:
        return "HX{0}-{1:03d}".format(n // 1000, n % 1000)
    if style == 4:
        return "CB-{0}".format(n)
    return "MN-{0}".format(n)


def check_orders():
    for order in ORDERS:
        if sorted(order) != sorted(PARTS) or len(order) != len(set(order)):
            raise RuntimeError("section order is missing a block")


def fmt_items(kind, items):
    if kind == 0:
        rows = ["Description    Qty    Unit"]
        rows.extend(
            "{0}    {1}    {2}".format(it["name"], it["quantity"], it["unit_text"])
            for it in items
        )
        return "\n".join(rows)
    if kind == 1:
        return "\n".join(
            "{0} of {1} at {2} each".format(it["quantity"], it["name"], it["unit_text"])
            for it in items
        )
    if kind == 2:
        return "\n".join(
            "Picked {0} | {1} | unit {2}".format(it["quantity"], it["name"], it["unit_text"])
            for it in items
        )
    if kind == 3:
        return "\n".join(
            "{0}\n  {1} at {2}".format(it["name"], it["quantity"], it["unit_text"])
            for it in items
        )
    if kind == 4:
        return "\n".join(
            "Packed {0} of {1}, listed at {2} each.".format(it["quantity"], it["name"], it["unit_text"])
            for it in items
        )
    if kind == 5:
        rows = ["Qty    Description    Declared unit value"]
        rows.extend(
            "{0}    {1}    {2}".format(it["quantity"], it["name"], it["unit_text"])
            for it in items
        )
        return "\n".join(rows)
    if kind == 6:
        rows = ["Unit    Product    Qty"]
        rows.extend(
            "{0}    {1}    {2}".format(it["unit_text"], it["name"], it["quantity"])
            for it in items
        )
        return "\n".join(rows)
    if kind == 7:
        return "\n".join(
            "Shelf count {0} for {1}, price {2} each.".format(it["quantity"], it["name"], it["unit_text"])
            for it in items
        )
    if kind == 8:
        return "\n".join(
            "Load {0} of {1} at unit {2}".format(it["quantity"], it["name"], it["unit_text"])
            for it in items
        )
    return "\n".join(
        "qty {0} | unit {1} | {2}".format(it["quantity"], it["unit_text"], it["name"])
        for it in items
    )


def buyer_block(kind, d):
    name = d["customer_name"]
    email = d["customer_email"]
    city = d["destination_city"]
    place = d["place"]
    blocks = [
        "Sold to\n{0}\n{1}\nDestination {2}\nOrigin {3}".format(name, email, city, place),
        "Buyer {0}\nReach {1}\nAddressed to {2}\nFrom {3}".format(name, email, city, place),
        "Customer {0} ({1})\nGoing to {2}\nOrigin {3}".format(name, email, city, place),
        "{0}\n{1}\nShip-to {2}\nShop {3}".format(name, email, city, place),
        "Write {0} at {1}. The parcel is for {2}. Desk {3}.".format(name, email, city, place),
        "Consignee {0}\nNotify {1}\nConsignee city {2}\nShipper {3}".format(name, email, city, place),
        "Account {0} | {1}\nRoute ends at {2}\nCounter {3}".format(name, email, city, place),
        "Filed for {0}. Mail {1}. Parcel city {2}. Office {3}.".format(name, email, city, place),
        "Stop for {0}\nContact {1}\nStop city {2}\nGate {3}".format(name, email, city, place),
        "Card B buyer {0}\n{1}\nLabel city {2}\nTable {3}".format(name, email, city, place),
    ]
    return blocks[kind]


def dates_block(kind, d):
    head = "{0} {1}".format(ORDER_HEAD[kind], d["order_number"])
    rest = DATE_REST[kind].format(
        o=d["order_date"], s=d["ship_date"], e=d["estimated_delivery"]
    )
    return head + "\n" + rest


def ship_block(kind, d):
    c = d["carrier"]
    t = d["tracking_number"]
    blocks = [
        "Hauler {0}\nTracking number {1}".format(c, t),
        "Via {0}\nTracking number {1}".format(c, t),
        "Tendered to {0}\nTracking number {1}".format(c, t),
        "Carrier {0}\nTracking number {1}".format(c, t),
        "The carrier is {0}. The tracking number is {1}.".format(c, t),
        "Carrier name {0}\nTracking number {1}".format(c, t),
        "Shipped with {0}\nTracking number {1}".format(c, t),
        "Carrier {0}. Tracking number {1}.".format(c, t),
        "Carrier on the door {0}\nTracking number {1}".format(c, t),
        "Card A carrier {0}\nTracking number {1}".format(c, t),
    ]
    return blocks[kind]


def money_block(kind, d):
    labels = MONEY[kind]
    total = d["total_text"]
    if kind == 3 and d["currency"] == "USD":
        total = "$" + total
    lines = [
        "{0} {1}".format(labels[0], d["sub_text"]),
        "{0} {1}".format(labels[1], d["ship_text"]),
        "{0} {1}".format(labels[2], d["tax_text"]),
        "{0} {1}".format(labels[3], total),
        "{0}, {1}, and {2} add to the {3}.".format(labels[0], labels[1], labels[2], labels[3]),
    ]
    return "\n".join(lines)


def render(kind, d):
    shop, _place = SHOPS[kind]
    parts = {
        "header": "{0}\n{1}\nClerk {2}".format(HEADERS[kind], shop, d["clerk"]),
        "color": COLOR[kind],
        "work": d["work"],
        "buyer": buyer_block(kind, d),
        "dates": dates_block(kind, d),
        "items": fmt_items(kind, d["items"]),
        "money": money_block(kind, d),
        "pay": "{0} {1}.".format(PAY_PREFIX[kind], d["pay_cue"]),
        "cur": "{0} {1}.".format(CUR_PREFIX[kind], d["cur_cue"]),
        "ship": ship_block(kind, d),
    }
    return "\n\n".join(parts[key] for key in ORDERS[kind]) + "\n"


def make_id(i):
    body = "t144-{0:02d}".format(i)
    if not 1 <= len(body) <= 40:
        raise RuntimeError("id length")
    return "v-" + body


def build(seed, n_rows):
    check_orders()
    if n_rows <= 0:
        return []
    draw = Draw(seed)
    payments = assign_cycle(["paid", "partially_paid", "unpaid"], n_rows, draw)
    currencies = assign_cycle(["USD", "EUR", "GBP"], n_rows, draw)
    pay_cues = assign_cues(payments, PAY_CUES, ["paid", "partially_paid", "unpaid"], draw)
    cur_cues = assign_cues(currencies, CUR_CUES, ["USD", "EUR", "GBP"], draw)
    templates = assign_cycle(list(range(10)), n_rows, draw)
    counts = assign_cycle([1, 2, 3, 4], n_rows, draw)
    domains = assign_cycle(["example.com", "example.org", "example.net"], n_rows, draw)
    styles = assign_cycle([0, 1, 2, 3, 4, 5], n_rows, draw)
    carriers = assign_cycle(CARRIERS, n_rows, draw)
    roles = assign_roles(n_rows, draw)
    firsts = draw.shuffle(FIRSTS)
    last_pool = draw.shuffle(LASTS)
    city_pool = draw.shuffle(CITIES)
    if n_rows - 1 > len(last_pool):
        last_pool = extend_names(last_pool, n_rows - 1, "Extra")
    if n_rows - 1 > len(city_pool):
        city_pool = extend_names(city_pool, n_rows - 1, "Extra")
    if n_rows > len(firsts):
        firsts = extend_names(firsts, n_rows, "Extra")
    hy_pos = draw.inte(n_rows)
    city_pos = draw.inte(n_rows)
    lasts = place_forced(last_pool, "Beck-Hale", n_rows, hy_pos)
    cities = place_forced(city_pool, "Fennel Cross", n_rows, city_pos)
    rows = []
    for i in range(n_rows):
        kind = templates[i]
        role = roles[i]
        offset = draw.inte(280)
        ship_gap = draw.inte(4)
        eta_gap = 1 + draw.inte(6)
        if role == "sameday":
            ship_gap = 0
        if role == "longhaul":
            ship_gap = 2
            eta_gap = 12
        order_d = datetime.date(2026, 1, 15) + datetime.timedelta(days=offset)
        ship_d = order_d + datetime.timedelta(days=ship_gap)
        eta_d = ship_d + datetime.timedelta(days=eta_gap)
        ship_cents = (4 + draw.inte(9)) * 100
        tax_cents = draw.inte(9) * 125
        if role == "freeship":
            ship_cents = 0
            tax_cents = 0
        catalog = draw.shuffle(PRODUCTS)
        qtys = [1 + draw.inte(5) for _ in range(4)]
        if role == "bulkqty":
            qtys[0] = 12
        if role == "singleqty":
            qtys = [1, 1, 1, 1]
        count = counts[i]
        picked = list(catalog[:count])
        if role == "bulkqty":
            lamp = ("Brass Desk Lamp", 8900)
            rest = [p for p in catalog if p[0] != lamp[0]]
            picked = [lamp] + rest[: count - 1]
        if not any(cents % 100 for _name, cents in picked):
            used = {name for name, _cents in picked}
            repl = None
            for product in PRODUCTS:
                if product[1] % 100 and product[0] not in used:
                    repl = product
                    break
            if repl is not None and not (role == "bulkqty" and count == 1):
                picked[-1] = repl
        serial = 300000 + i * 1000 + draw.inte(1000)
        order_number = format_order(styles[i], serial)
        carrier, prefix = carriers[i]
        tnum = 1000000 + i * 10000 + draw.inte(10000)
        if i % 2 == 0:
            tracking = "{0}{1}".format(prefix, tnum)
        else:
            tracking = "{0}-{1}".format(prefix, tnum)
        first = firsts[i]
        last = lasts[i]
        customer_name = "{0} {1}".format(first, last)
        customer_email = "{0}.{1}@{2}".format(first.lower(), last.lower(), domains[i])
        items = []
        facts_items = []
        sub = 0
        for j, (name, cents) in enumerate(picked):
            qty = qtys[j]
            unit_number, unit_text = money_parts(cents)
            sub += qty * cents
            items.append({"name": name, "quantity": qty, "unit_text": unit_text})
            facts_items.append({"name": name, "quantity": qty, "unit_price": unit_number})
        total_cents = sub + ship_cents + tax_cents
        sub_text = money_parts(sub)[1]
        ship_text = money_parts(ship_cents)[1]
        tax_text = money_parts(tax_cents)[1]
        total_number, total_text = money_parts(total_cents)
        payment = payments[i]
        currency = currencies[i]
        shop, place = SHOPS[kind]
        doc = {
            "shop": shop,
            "place": place,
            "clerk": CLERKS[kind],
            "work": WORK_PAID[kind] if payment == "paid" else WORK_OPEN[kind],
            "customer_name": customer_name,
            "customer_email": customer_email,
            "destination_city": cities[i],
            "order_number": order_number,
            "order_date": order_d.isoformat(),
            "ship_date": ship_d.isoformat(),
            "estimated_delivery": eta_d.isoformat(),
            "carrier": carrier,
            "tracking_number": tracking,
            "items": items,
            "sub_text": sub_text,
            "ship_text": ship_text,
            "tax_text": tax_text,
            "total_text": total_text,
            "pay_cue": pay_cues[i],
            "cur_cue": cur_cues[i],
            "currency": currency,
        }
        text = render(kind, doc)
        facts = {
            "order_number": order_number,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "order_date": order_d.isoformat(),
            "payment_status": payment,
            "shipment": {
                "carrier": carrier,
                "tracking_number": tracking,
                "ship_date": ship_d.isoformat(),
                "estimated_delivery": eta_d.isoformat(),
                "destination_city": cities[i],
            },
            "items": facts_items,
            "order_total": total_number,
            "currency": currency,
        }
        rows.append({
            "id": make_id(i),
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def is_word_char(ch):
    return ch.isalnum() or ch == "_"


def contains_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ""
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else ""
        before_ok = before == "" or not is_word_char(before)
        after_ok = after == "" or not is_word_char(after)
        if before_ok and after_ok:
            return True
        start = i + 1


def extract_numbers(text):
    found = []
    i = 0
    n = len(text)
    while i < n:
        j = i
        if text[j] == "$":
            j += 1
        neg = False
        if j < n and text[j] == "-":
            prev = text[j - 1] if j else " "
            nxt = text[j + 1] if j + 1 < n else ""
            if nxt.isdigit() and not is_word_char(prev):
                neg = True
                j += 1
            else:
                i += 1
                continue
        if j < n and text[j].isdigit():
            k = j
            while k < n and text[k].isdigit():
                k += 1
            while (
                k < n
                and text[k] == ","
                and k + 3 < n
                and text[k + 1:k + 4].isdigit()
                and (k + 4 == n or not text[k + 4].isdigit())
            ):
                k = k + 4
            if k < n and text[k] == "." and k + 1 < n and text[k + 1].isdigit():
                k += 1
                while k < n and text[k].isdigit():
                    k += 1
            token = text[j:k].replace(",", "")
            if neg:
                token = "-" + token
            found.append(decimal.Decimal(token))
            i = k
            continue
        i += 1
    return found


def has_number(text, value):
    target = decimal.Decimal(str(value))
    for num in extract_numbers(text):
        if num == target:
            return True
    return False


def fold_input(text):
    return " ".join(text.lower().split())


def wording_key(text):
    chars = []
    prev_digit = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                chars.append("0")
            prev_digit = True
        else:
            prev_digit = False
            chars.append(ch)
    return " ".join("".join(chars).split())


def cue_hits(text, cue_map):
    hits = []
    for value, phrases in cue_map.items():
        for phrase in phrases:
            if contains_phrase(text, phrase):
                hits.append((value, phrase))
    return hits


def valid_id(value):
    if not value.startswith("v-"):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def validate(rows):
    folds = []
    wordings = []
    ids = []
    kinds = []
    payments = []
    currencies = []
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise SystemExit("row keys")
        if row["sample_no"] != SAMPLE_NO or type(row["sample_no"]) is not int:
            raise SystemExit("sample_no")
        if not valid_id(row["id"]):
            raise SystemExit("id")
        ids.append(row["id"])
        text = row["input"]
        if type(text) is not str or not text.strip():
            raise SystemExit("empty input")
        text.encode("ascii")
        facts = row["facts"]
        if set(facts) != {
            "order_number", "customer_name", "customer_email", "order_date",
            "payment_status", "shipment", "items", "order_total", "currency",
        }:
            raise SystemExit("facts keys")
        ship = facts["shipment"]
        if set(ship) != {
            "carrier", "tracking_number", "ship_date", "estimated_delivery", "destination_city",
        }:
            raise SystemExit("shipment keys")
        if not facts["items"]:
            raise SystemExit("no items")
        strings = [
            facts["order_number"], facts["customer_name"], facts["customer_email"],
            facts["order_date"], ship["carrier"], ship["tracking_number"],
            ship["ship_date"], ship["estimated_delivery"], ship["destination_city"],
        ]
        for item in facts["items"]:
            if set(item) != {"name", "quantity", "unit_price"}:
                raise SystemExit("item keys")
            if type(item["quantity"]) is not int or item["quantity"] < 1:
                raise SystemExit("quantity")
            if type(item["unit_price"]) not in (int, float):
                raise SystemExit("unit price type")
            if type(item["name"]) is not str or not item["name"].strip():
                raise SystemExit("item name")
            strings.append(item["name"])
            if not has_number(text, item["quantity"]) or not has_number(text, item["unit_price"]):
                raise SystemExit("item number missing")
        if type(facts["order_total"]) not in (int, float):
            raise SystemExit("total type")
        if not has_number(text, facts["order_total"]):
            raise SystemExit("total missing")
        for bit in strings:
            if type(bit) is not str or bit.strip() == "" or bit != bit.strip():
                raise SystemExit("bad string fact")
            if not contains_phrase(text, bit):
                raise SystemExit("phrase missing")
        if facts["payment_status"] not in PAY_CUES or facts["currency"] not in CUR_CUES:
            raise SystemExit("enum")
        pay_found = cue_hits(text, PAY_CUES)
        cur_found = cue_hits(text, CUR_CUES)
        if len(pay_found) != 1 or pay_found[0][0] != facts["payment_status"]:
            raise SystemExit("pay cue")
        if len(cur_found) != 1 or cur_found[0][0] != facts["currency"]:
            raise SystemExit("cur cue")
        for slug in SLUGS:
            if slug in text:
                raise SystemExit("slug")
        if text.count("@") != 1:
            raise SystemExit("email count")
        low = text.lower()
        for word in ("e-mail", "confirmation", "transaction", "shipment"):
            if word not in low:
                raise SystemExit("coverage word")
        if facts["payment_status"] == "paid" and "completed" not in low:
            raise SystemExit("completed")
        order_d = datetime.date.fromisoformat(facts["order_date"])
        ship_d = datetime.date.fromisoformat(ship["ship_date"])
        eta_d = datetime.date.fromisoformat(ship["estimated_delivery"])
        if not (order_d <= ship_d < eta_d):
            raise SystemExit("dates")
        if ship["destination_city"] == "Millward":
            raise SystemExit("city")
        header_hits = [k for k, header in enumerate(HEADERS) if header in text]
        if len(header_hits) != 1:
            raise SystemExit("header")
        kinds.append(header_hits[0])
        payments.append(facts["payment_status"])
        currencies.append(facts["currency"])
        folds.append(fold_input(text))
        wordings.append(wording_key(text))
    if len(set(ids)) != len(ids):
        raise SystemExit("duplicate id")
    if len(set(folds)) != len(folds):
        raise SystemExit("duplicate input")
    n = len(rows)
    if n >= 2:
        if len(set(payments)) < 2 or len(set(currencies)) < 2:
            raise SystemExit("enum variety")
        counts = {}
        for key in wordings:
            counts[key] = counts.get(key, 0) + 1
        if max(counts.values()) > n / 2.0:
            raise SystemExit("wording variety")
        kind_counts = {}
        for kind in kinds:
            kind_counts[kind] = kind_counts.get(kind, 0) + 1
        if max(kind_counts.values()) > n / 2.0:
            raise SystemExit("layout variety")
    if n >= 10 and len(set(kinds)) < 10:
        raise SystemExit("layouts")
    if n >= 3 and (len(set(payments)) < 3 or len(set(currencies)) < 3):
        raise SystemExit("enum spread")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True, dest="per_task")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    rows = build(args.seed, args.per_task)
    validate(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
