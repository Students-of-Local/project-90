import argparse
import hashlib
import json
import sys


SAMPLE_NO = 140

CATALOG = [
    ("Yellow Dent Corn", "bushels"),
    ("White Club Wheat", "bushels"),
    ("Clear Hilum Soybeans", "bushels"),
    ("Malting Barley", "bushels"),
    ("Pearl Millet", "bushels"),
    ("Cereal Rye", "bushels"),
    ("Hulless Oats", "bushels"),
    ("Grain Sorghum", "bushels"),
    ("Flax Seed", "bushels"),
    ("Valley Alfalfa", "tons"),
    ("Timothy Hay", "bales"),
    ("Sudan Grass", "tons"),
    ("Crimson Clover", "bales"),
    ("Upland Cotton", "bales"),
    ("Pinto Beans", "sacks"),
    ("Burbank Potatoes", "sacks"),
    ("Sweet Onions", "sacks"),
    ("Valencia Oranges", "cartons"),
    ("Roma Tomatoes", "cartons"),
    ("Honeycrisp Apples", "cartons"),
    ("Bartlett Pears", "cartons"),
    ("Bell Peppers", "crates"),
    ("Acorn Squash", "crates"),
    ("Field Peas", "crates"),
    ("Sugar Beets", "tons"),
    ("Confection Sunflower", "sacks"),
    ("Basmati Rice", "sacks"),
    ("Napa Cabbage", "crates"),
]

CUSTOMERS = [
    "North Bend Feed",
    "Cedar Grove Dairy",
    "Plainfield Bakery",
    "Elm River Elevator",
    "Harper Poultry",
    "Oak Lane Mill",
    "Summit Creamery",
    "West Fork Grocers",
    "Maple Street Market",
    "Red Barn Cooperative",
    "Lakeside Milling",
    "Pioneer Hatchery",
    "Golden Sheaf Foods",
    "Twin Oaks Dairy",
    "Riverbend Bakery",
    "Fairview Feedlot",
    "Ashland Provisions",
    "Quarry Road Mill",
    "Blue Heron Foods",
    "Little Sandy Dairy",
    "Orchard Gate Bakery",
    "Highline Feeders",
    "Dover County Mill",
    "Pine Notch Creamery",
]

PLACES = [
    "Marlow County Elevator",
    "Hensley Produce Desk",
    "Sable Ridge Buying Office",
    "Coldwater Yard",
    "Eastwell Commodity Desk",
    "Briar Fork Warehouse",
    "Linton Growers Exchange",
    "Moss Hollow Shed",
    "Carter Lane Buying Room",
    "Weston Lane Office",
]

CLERKS = [
    "A. Pell",
    "J. Ortega",
    "M. Cho",
    "S. Adler",
    "R. Singh",
    "L. Brooks",
    "K. Novak",
    "T. Hale",
    "P. Okonkwo",
    "D. Berg",
]

DATES = [
    "March twelfth",
    "April third",
    "May eighteenth",
    "June sixth",
    "July ninth",
    "August fourth",
    "September eleventh",
    "October seventh",
    "November sixteenth",
    "December fifth",
    "January twentieth",
    "February eighth",
]

HAULS = ["truck", "rail", "barge"]

PREFIXES = ["PO-", "SO-", "BK-", "EL-", "WO-", "LN-", "TK-", "RF-", "HB-", "YD-"]

CUES = {
    "confirmed": ("confirmed", "firm", "booked"),
    "cancelled": ("cancelled", "canceled", "void"),
    "on_hold": ("on hold", "hold", "held"),
}

CUE_LIST = (
    "confirmed",
    "firm",
    "booked",
    "cancelled",
    "canceled",
    "void",
    "on hold",
    "held",
    "hold",
)

# Ten document shapes. Figures and names come from the seed; the shapes stay put
# so every run still reviews mixed tickets, not one memorized sheet.
SPECS = [
    {
        "orders": [
            (0, "confirmed", "booked", "normal"),
            (0, "cancelled", "void", "large"),
            (1, "confirmed", "firm", "normal"),
            (1, "on_hold", "on hold", "large"),
            (2, "confirmed", "confirmed", "normal"),
        ],
        "stock": ["short", "cover", "zero"],
    },
    {
        "orders": [
            (0, "confirmed", "firm", "normal"),
            (0, "confirmed", "booked", "normal"),
            (1, "confirmed", "confirmed", "normal"),
            (1, "confirmed", "firm", "large"),
        ],
        "stock": ["cover", "short"],
    },
    {
        "orders": [
            (0, "cancelled", "canceled", "normal"),
            (0, "cancelled", "cancelled", "normal"),
            (1, "on_hold", "held", "normal"),
            (2, "confirmed", "booked", "normal"),
            (2, "cancelled", "void", "large"),
        ],
        "stock": ["pos", "pos", "zero", "pos"],
    },
    {
        "orders": [
            (0, "confirmed", "confirmed", "normal"),
            (0, "on_hold", "hold", "normal"),
            (0, "cancelled", "canceled", "large"),
        ],
        "stock": ["mid"],
    },
    {
        "orders": [
            (0, "confirmed", "firm", "normal"),
            (0, "confirmed", "booked", "normal"),
            (0, "cancelled", "void", "normal"),
            (1, "confirmed", "confirmed", "normal"),
            (1, "on_hold", "on hold", "large"),
        ],
        "stock": ["exact", "cover"],
    },
    {
        "orders": [
            (0, "confirmed", "booked", "normal"),
            (0, "confirmed", "firm", "normal"),
            (0, "confirmed", "confirmed", "normal"),
            (0, "on_hold", "held", "large"),
            (1, "cancelled", "cancelled", "normal"),
            (2, "confirmed", "booked", "normal"),
        ],
        "stock": ["short", "pos", "cover"],
    },
    {
        "orders": [
            (0, "confirmed", "confirmed", "normal"),
            (1, "cancelled", "void", "normal"),
            (2, "on_hold", "hold", "normal"),
            (3, "confirmed", "firm", "normal"),
            (3, "confirmed", "booked", "normal"),
            (1, "on_hold", "on hold", "normal"),
            (0, "cancelled", "canceled", "large"),
        ],
        "stock": ["short", "zero", "pos", "exact"],
    },
    {
        "orders": [
            (0, "confirmed", "firm", "normal"),
            (0, "confirmed", "booked", "large"),
            (1, "on_hold", "held", "normal"),
            (1, "on_hold", "hold", "large"),
        ],
        "stock": ["short", "pos"],
    },
    {
        "orders": [
            (0, "confirmed", "confirmed", "small"),
            (1, "cancelled", "canceled", "small"),
        ],
        "stock": ["mid", "pos", "pos"],
        "small": True,
    },
    {
        "orders": [
            (0, "confirmed", "booked", "normal"),
            (1, "confirmed", "firm", "normal"),
            (0, "on_hold", "on hold", "large"),
            (1, "cancelled", "void", "normal"),
            (0, "confirmed", "confirmed", "normal"),
            (1, "on_hold", "held", "large"),
        ],
        "stock": ["short", "cover"],
        "repeat_customer": True,
    },
]

RANGES = {
    "normal": (180, 4200),
    "large": (5000, 9800),
    "small": (40, 85),
}


def _digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def u(self, mod):
        self.n += 1
        digest = _digest(self.seed, self.n)
        return int.from_bytes(digest[:8], "big") % mod


def shuffle(st, items):
    out = list(items)
    for i in range(len(out) - 1, 0, -1):
        j = st.u(i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def clashes(a, b):
    if a == 0 or b == 0:
        return a == b
    sa = str(a)
    sb = str(b)
    if sa == sb:
        return True
    if sa.startswith(sb) or sb.startswith(sa) or sa.endswith(sb) or sb.endswith(sa):
        return True
    return False


def clashes_any(n, banned):
    for b in banned:
        if clashes(n, b):
            return True
    return False


def draw_range(st, lo, hi, banned):
    if hi < lo:
        raise RuntimeError("empty range")
    span = hi - lo + 1
    for _ in range(8000):
        n = lo + st.u(span)
        if not clashes_any(n, banned):
            return n
    raise RuntimeError("draw_range")


def draw_exact_pair(st, banned, lo, hi):
    span = hi - lo + 1
    for _ in range(8000):
        q1 = lo + st.u(span)
        q2 = lo + st.u(span)
        if clashes_any(q1, banned) or clashes_any(q2, set(banned) | {q1}):
            continue
        total = q1 + q2
        if clashes_any(total, set(banned) | {q1, q2}):
            continue
        return q1, q2, total
    raise RuntimeError("draw_exact_pair")


def count_phrase(text, phrase):
    found = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return found
        end = i + len(phrase)
        left = i == 0 or not text[i - 1].isalnum()
        right = end == len(text) or not text[end].isalnum()
        if left and right:
            found += 1
            start = end
        else:
            start = i + 1


def has_phrase(text, phrase):
    return count_phrase(text, phrase) >= 1


def has_number(text, n):
    s = str(n)
    start = 0
    while True:
        i = text.find(s, start)
        if i < 0:
            return False
        end = i + len(s)
        if i > 0 and (text[i - 1].isalnum() or text[i - 1] == "-"):
            start = i + 1
            continue
        if end < len(text) and (text[end].isalnum() or text[end] == "-"):
            start = i + 1
            continue
        return True


def materialize(st, index, spec):
    place = PLACES[st.u(len(PLACES))]
    clerk = CLERKS[st.u(len(CLERKS))]
    date = DATES[st.u(len(DATES))]
    haul = HAULS[st.u(len(HAULS))]
    chosen = shuffle(st, CATALOG)[: len(spec["stock"])]
    customers = shuffle(st, CUSTOMERS)
    prefix = PREFIXES[index % len(PREFIXES)]
    slots = []
    for oi, (pi, status, cue, size) in enumerate(spec["orders"]):
        if cue not in CUES[status]:
            raise RuntimeError("cue")
        if spec.get("repeat_customer"):
            customer = customers[oi % 2]
        else:
            customer = customers[oi]
        slots.append(
            {
                "pi": pi,
                "status": status,
                "cue": cue,
                "size": size,
                "customer": customer,
            }
        )
    banned = set()
    on_hand = [None] * len(chosen)
    for pi, mode in enumerate(spec["stock"]):
        if mode != "exact":
            continue
        conf = [s for s in slots if s["pi"] == pi and s["status"] == "confirmed"]
        if len(conf) != 2:
            raise RuntimeError("exact slots")
        lo, hi = RANGES[conf[0]["size"]]
        if conf[1]["size"] != conf[0]["size"]:
            raise RuntimeError("exact size")
        q1, q2, total = draw_exact_pair(st, banned, lo, hi)
        conf[0]["quantity"] = q1
        conf[1]["quantity"] = q2
        banned.update((q1, q2, total))
        on_hand[pi] = total
    for slot in slots:
        if "quantity" in slot:
            continue
        lo, hi = RANGES[slot["size"]]
        q = draw_range(st, lo, hi, banned)
        slot["quantity"] = q
        banned.add(q)
    products = []
    for pi, (name, unit) in enumerate(chosen):
        mode = spec["stock"][pi]
        demand = sum(
            s["quantity"] for s in slots if s["pi"] == pi and s["status"] == "confirmed"
        )
        if mode == "pos" and demand != 0:
            raise RuntimeError("pos")
        if mode in ("short", "mid", "cover", "exact") and demand <= 0:
            raise RuntimeError("demand")
        if mode == "exact":
            qty = on_hand[pi]
        elif mode == "zero":
            qty = 0
            banned.add(0)
        elif mode == "pos":
            if spec.get("small"):
                qty = draw_range(st, 40, 85, banned)
            else:
                qty = draw_range(st, 40, 2500, banned)
            banned.add(qty)
        elif mode in ("short", "mid"):
            qty = draw_range(st, 10, demand - 1, banned)
            banned.add(qty)
        elif mode == "cover":
            qty = None
            for _ in range(8000):
                extra = 30 + st.u(900)
                total = demand + extra
                if not clashes_any(total, banned):
                    qty = total
                    break
            if qty is None:
                raise RuntimeError("cover")
            banned.add(qty)
        else:
            raise RuntimeError(mode)
        on_hand[pi] = qty
        products.append({"name": name, "unit": unit, "on_hand": qty, "on_txt": str(qty)})
    orders = []
    for slot in slots:
        serial = draw_range(st, 1000, 9999, banned)
        banned.add(serial)
        prod = products[slot["pi"]]
        orders.append(
            {
                "order_no": prefix + str(serial),
                "customer": slot["customer"],
                "product": prod["name"],
                "quantity": slot["quantity"],
                "qty_txt": str(slot["quantity"]),
                "status": slot["status"],
                "cue": slot["cue"],
                "unit": prod["unit"],
            }
        )
    return {
        "place": place,
        "clerk": clerk,
        "date": date,
        "haul": haul,
        "products": products,
        "orders": orders,
    }


def layout_house(d):
    lines = [
        d["place"],
        "Farm products buying desk",
        "internal copy of the house sheet",
        "Buyer packet " + d["date"],
        "Clerk " + d["clerk"],
        "Outbound " + d["haul"] + ".",
        "Floor count, measure, then commodity",
    ]
    for p in d["products"]:
        lines.append(p["on_txt"] + " | " + p["unit"] + " | " + p["name"])
    lines.append("Open orders for these products")
    lines.append("Amount, mark, commodity, account, ticket, measure")
    for o in d["orders"]:
        lines.append(
            o["qty_txt"]
            + " | "
            + o["cue"]
            + " | "
            + o["product"]
            + " | "
            + o["customer"]
            + " | "
            + o["order_no"]
            + " | "
            + o["unit"]
        )
    lines.append("Filed in the left drawer.")
    return "\n".join(lines)


def layout_bin(d):
    lines = [
        d["place"],
        "Buyer desk, farm products",
        "internal copy of the bin note",
        "Copied by " + d["clerk"] + " " + d["date"],
        "The " + d["haul"] + " list is posted.",
        "What is sitting in the house",
    ]
    for p in d["products"]:
        lines.append(
            p["name"]
            + " is kept in "
            + p["unit"]
            + " and the morning count was "
            + p["on_txt"]
            + "."
        )
    lines.append("Orders the sales desk left at the spike")
    for o in d["orders"]:
        lines.append(
            o["order_no"]
            + " from "
            + o["customer"]
            + " asks "
            + o["qty_txt"]
            + " "
            + o["unit"]
            + " of "
            + o["product"]
            + " and the desk mark is "
            + o["cue"]
            + "."
        )
    lines.append("Left at the buyer spike.")
    return "\n".join(lines)


def layout_yard(d):
    lines = [
        "YARD LOG",
        d["place"],
        "internal copy of the yard log",
        "Shift clerk " + d["clerk"],
        "Day " + d["date"],
        "Shipper mode " + d["haul"] + ".",
        "Commodity / measure / now in shed",
    ]
    for p in d["products"]:
        lines.append(p["name"] + " / " + p["unit"] + " / " + p["on_txt"])
    lines.append("Order register for the yard products")
    for o in d["orders"]:
        lines.append(
            o["order_no"]
            + " ; "
            + o["customer"]
            + " ; "
            + o["product"]
            + " ; "
            + o["qty_txt"]
            + " "
            + o["unit"]
            + " ; "
            + o["cue"]
        )
    lines.append("Copied from the yard clipboard.")
    return "\n".join(lines)


def layout_mail(d):
    lines = [
        "From " + d["clerk"],
        d["place"],
        "internal copy of the mail stack",
        "Written " + d["date"],
        "Subject house counts and the ticket stack",
        "We are loading the " + d["haul"] + " today.",
        "House counts",
    ]
    for p in d["products"]:
        lines.append(
            "Commodity "
            + p["name"]
            + " kept in "
            + p["unit"]
            + " with "
            + p["on_txt"]
            + " in the house."
        )
    lines.append("Orders in the ticket stack, top to bottom")
    for o in d["orders"]:
        lines.append(
            "Ticket "
            + o["order_no"]
            + " for "
            + o["customer"]
            + " lists "
            + o["product"]
            + " at "
            + o["qty_txt"]
            + " "
            + o["unit"]
            + " and is marked "
            + o["cue"]
            + "."
        )
    lines.append("Sent to the buying room.")
    return "\n".join(lines)


def layout_week(d):
    lines = [
        d["place"],
        "internal copy of the weekly buying sheet",
        "Written " + d["date"] + " by " + d["clerk"],
        "Transport this week is " + d["haul"] + ".",
        "In the house this week",
    ]
    for p in d["products"]:
        lines.append(
            "In the house: " + p["on_txt"] + " " + p["unit"] + " of " + p["name"] + "."
        )
    lines.append("Orders called in, oldest first")
    for o in d["orders"]:
        lines.append(
            "Account "
            + o["customer"]
            + " marked "
            + o["cue"]
            + " for "
            + o["qty_txt"]
            + " "
            + o["unit"]
            + " of "
            + o["product"]
            + " under ticket "
            + o["order_no"]
            + "."
        )
    lines.append("Closed for the week.")
    return "\n".join(lines)


def layout_fax(d):
    lines = [
        "FACSIMILE",
        d["place"],
        "internal copy of the fax strip",
        "Operator " + d["clerk"],
        "Sent " + d["date"],
        "Carrier mode " + d["haul"] + ".",
        "Inventory strip",
    ]
    for p in d["products"]:
        lines.append(
            "Item "
            + p["name"]
            + " measure "
            + p["unit"]
            + " floor tally "
            + p["on_txt"]
            + "."
        )
    lines.append("Customer orders for stocked products")
    for o in d["orders"]:
        lines.append(
            "Ref "
            + o["order_no"]
            + " who "
            + o["customer"]
            + " what "
            + o["product"]
            + " how many "
            + o["qty_txt"]
            + " "
            + o["unit"]
            + " mark "
            + o["cue"]
            + "."
        )
    lines.append("End of facsimile.")
    return "\n".join(lines)


def layout_cards(d):
    lines = [
        d["place"],
        "internal copy of the card file",
        "Transcribed " + d["date"] + " by " + d["clerk"],
        "Leaves by " + d["haul"] + ".",
        "Stock cards",
    ]
    for p in d["products"]:
        lines.append(
            "Stock card name "
            + p["name"]
            + " counted in "
            + p["unit"]
            + " physical count "
            + p["on_txt"]
            + "."
        )
    lines.append("Order cards for those products")
    for o in d["orders"]:
        lines.append(
            "Order card number "
            + o["order_no"]
            + " sold to "
            + o["customer"]
            + " goods "
            + o["product"]
            + " amount "
            + o["qty_txt"]
            + " "
            + o["unit"]
            + " paper reads "
            + o["cue"]
            + "."
        )
    lines.append("End of the card file.")
    return "\n".join(lines)


def layout_ledger(d):
    lines = [
        "Stores ledger",
        d["place"],
        "internal copy of the stores ledger",
        "Balanced " + d["date"] + " by " + d["clerk"],
        "Movement is " + d["haul"] + ".",
        "Balances brought forward",
    ]
    for p in d["products"]:
        lines.append(p["on_txt"] + " " + p["unit"] + " remain of " + p["name"] + ".")
    lines.append("Orders entered against those products")
    for o in d["orders"]:
        lines.append(
            o["qty_txt"]
            + " "
            + o["unit"]
            + " for "
            + o["customer"]
            + " under "
            + o["order_no"]
            + " goods "
            + o["product"]
            + " entry "
            + o["cue"]
            + "."
        )
    lines.append("Ledger line closed.")
    return "\n".join(lines)


def layout_shed(d):
    lines = [
        "Shed copy",
        d["place"],
        "internal copy of the shed copy",
        d["clerk"] + " walked the floor " + d["date"] + ".",
        "Gate traffic " + d["haul"] + ".",
        "Floor walk",
    ]
    for p in d["products"]:
        lines.append(p["name"] + " stored as " + p["unit"] + " saw " + p["on_txt"] + ".")
    lines.append("Clip of orders")
    for o in d["orders"]:
        lines.append(
            o["cue"]
            + " :: "
            + o["order_no"]
            + " :: "
            + o["customer"]
            + " :: "
            + o["product"]
            + " :: "
            + o["qty_txt"]
            + " "
            + o["unit"]
        )
    lines.append("End of the shed copy.")
    return "\n".join(lines)


def layout_notes(d):
    lines = [
        "Morning notes",
        d["place"],
        "internal copy of the morning notes",
        d["date"] + ". Taken by " + d["clerk"] + ".",
        "Morning haul is " + d["haul"] + ".",
        "The shed reported",
    ]
    for p in d["products"]:
        lines.append(
            "Shed reported " + p["name"] + " with " + p["on_txt"] + " " + p["unit"] + "."
        )
    lines.append("Orders read aloud")
    for o in d["orders"]:
        lines.append(
            o["customer"]
            + " ticket "
            + o["order_no"]
            + " covers "
            + o["product"]
            + " for "
            + o["qty_txt"]
            + " "
            + o["unit"]
            + " and was called "
            + o["cue"]
            + "."
        )
    lines.append("Notes stop here.")
    return "\n".join(lines)


LAYOUTS = [
    layout_house,
    layout_bin,
    layout_yard,
    layout_mail,
    layout_week,
    layout_fax,
    layout_cards,
    layout_ledger,
    layout_shed,
    layout_notes,
]

BINDERS = [
    "alpha binder",
    "bravo binder",
    "cedar binder",
    "delta binder",
    "echo binder",
]


def check_hyphens(text):
    for i, ch in enumerate(text):
        if ch != "-":
            continue
        prev = text[i - 1] if i else ""
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if not (prev.isalpha() and nxt.isdigit()):
            raise RuntimeError("bad hyphen")


def validate_row(text, facts):
    if "on_hold" in text or "on_hand" in text or "order_no" in text:
        raise RuntimeError("schema key leaked")
    check_hyphens(text)
    products = facts["products"]
    orders = facts["orders"]
    if not products or not orders:
        raise RuntimeError("empty")
    order_nos = [o["order_no"] for o in orders]
    if len(set(order_nos)) != len(order_nos):
        raise RuntimeError("order nos")
    names = [p["name"] for p in products]
    if len(set(names)) != len(names):
        raise RuntimeError("names")
    for p in products:
        if p["name"].strip() == "" or p["unit"].strip() == "":
            raise RuntimeError("blank product")
        hits = [
            line
            for line in text.split("\n")
            if has_phrase(line, p["name"])
            and has_phrase(line, p["unit"])
            and has_number(line, p["on_hand"])
        ]
        if len(hits) < 1:
            raise RuntimeError("product line")
    for o in orders:
        if o["customer"].strip() == "" or o["order_no"].strip() == "" or o["product"].strip() == "":
            raise RuntimeError("blank order")
        unit = next(p["unit"] for p in products if p["name"] == o["product"])
        hits = [
            line
            for line in text.split("\n")
            if has_phrase(line, o["order_no"])
            and has_phrase(line, o["customer"])
            and has_phrase(line, o["product"])
            and has_phrase(line, unit)
            and has_phrase(line, o["cue"])
            and has_number(line, o["quantity"])
        ]
        if len(hits) != 1:
            raise RuntimeError("order line")
    for p in products:
        exp = 1 + sum(1 for o in orders if o["product"] == p["name"])
        if count_phrase(text, p["name"]) != exp:
            raise RuntimeError("name count")
    units = sorted({p["unit"] for p in products})
    for unit in units:
        exp = sum(1 for p in products if p["unit"] == unit)
        exp += sum(
            1
            for o in orders
            if next(p["unit"] for p in products if p["name"] == o["product"]) == unit
        )
        if count_phrase(text, unit) != exp:
            raise RuntimeError("unit count")
    for customer in sorted({o["customer"] for o in orders}):
        exp = sum(1 for o in orders if o["customer"] == customer)
        if count_phrase(text, customer) != exp:
            raise RuntimeError("customer count")
    for order_no in order_nos:
        if count_phrase(text, order_no) != 1:
            raise RuntimeError("order count")
    exp_cues = {phrase: 0 for phrase in CUE_LIST}
    for o in orders:
        exp_cues[o["cue"]] += 1
    exp_cues["hold"] += exp_cues["on hold"]
    for phrase in CUE_LIST:
        if count_phrase(text, phrase) != exp_cues[phrase]:
            raise RuntimeError("cue " + phrase)
    for line in text.split("\n"):
        if any(has_phrase(line, no) for no in order_nos):
            continue
        for phrase in CUE_LIST:
            if count_phrase(line, phrase):
                raise RuntimeError("stray cue")
    for p in products:
        if not has_number(text, p["on_hand"]):
            raise RuntimeError("stock missing")
    for o in orders:
        if not has_number(text, o["quantity"]):
            raise RuntimeError("qty missing")


def wording_key(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append("0")
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            if not out or out[-1] != " ":
                out.append(" ")
        else:
            out.append(text[i].lower())
            i += 1
    return "".join(out).strip()


def fold_input(text):
    return " ".join(text.lower().split())


def tally(items):
    out = {}
    for item in items:
        out[item] = out.get(item, 0) + 1
    return out


def to_facts(data):
    products = []
    for p in data["products"]:
        products.append({"name": p["name"], "unit": p["unit"], "on_hand": p["on_hand"]})
    orders = []
    for o in data["orders"]:
        orders.append(
            {
                "order_no": o["order_no"],
                "customer": o["customer"],
                "product": o["product"],
                "quantity": o["quantity"],
                "status": o["status"],
            }
        )
    return {"products": products, "orders": orders}


def build_row(st, index):
    spec = SPECS[index % len(SPECS)]
    data = materialize(st, index, spec)
    text = LAYOUTS[index % len(LAYOUTS)](data)
    cycle = index // len(SPECS)
    if cycle:
        text = text + "\n" + BINDERS[(cycle - 1) % len(BINDERS)]
    facts = to_facts(data)
    tagged = {
        "products": facts["products"],
        "orders": [],
    }
    for src, fact in zip(data["orders"], facts["orders"]):
        row = dict(fact)
        row["cue"] = src["cue"]
        tagged["orders"].append(row)
    validate_row(text, tagged)
    ident = "v-s0140-%02d" % index
    body = ident[2:]
    if not ident.startswith("v-") or not (1 <= len(body) <= 40):
        raise RuntimeError("id")
    return {"id": ident, "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def validate_set(rows):
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise RuntimeError("id unique")
    folded = [fold_input(r["input"]) for r in rows]
    if len(set(folded)) != len(folded):
        raise RuntimeError("input unique")
    keys = [wording_key(r["input"]) for r in rows]
    if len(rows) >= 2 and max(tally(keys).values()) * 2 > len(rows):
        raise RuntimeError("wording")
    statuses = set()
    for r in rows:
        if set(r.keys()) != {"id", "sample_no", "input", "facts"}:
            raise RuntimeError("keys")
        if r["sample_no"] != SAMPLE_NO:
            raise RuntimeError("sample")
        if "expected" in r:
            raise RuntimeError("answer key leaked")
        for o in r["facts"]["orders"]:
            statuses.add(o["status"])
    if len(rows) >= 2 and len(statuses) < 2:
        raise RuntimeError("enum")


def generate(seed, per_task):
    st = Bag(seed)
    rows = []
    for index in range(per_task):
        try:
            rows.append(build_row(st, index))
        except RuntimeError as exc:
            raise RuntimeError("row %s: %s" % (index, exc)) from exc
    validate_set(rows)
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args(argv)
    if args.per_task < 1:
        raise SystemExit(2)
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
