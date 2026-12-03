#!/usr/bin/env python3
"""Blind validation cases for online-merchant sales, revenue, and expense packets."""

import argparse
import hashlib
import json

SAMPLE_NO = 151
TASK_TAG = "t15735"

STATUS_CUES = {
    "shipped": ("Shipped", "Delivered"),
    "refunded": ("Refunded", "Returned"),
    "cancelled": ("Cancelled", "Canceled"),
}
CAT_CUES = {
    "cost_of_goods": ("COGS", "Inventory purchase", "Wholesale stock"),
    "shipping_postage": ("Postage", "Shipping labels", "Carrier charges"),
    "advertising": ("Ads", "Advertising", "Social promo"),
    "software": ("Software", "Subscription", "Accounting app"),
    "other": ("Packaging", "Office supplies", "Misc"),
}
CATS = ("cost_of_goods", "shipping_postage", "advertising", "software", "other")
ALL_CUES = tuple(
    cue
    for group in list(STATUS_CUES.values()) + list(CAT_CUES.values())
    for cue in group
)

FIRST = (
    "Bramble", "Lumen", "Kindred", "Marigold", "Silver", "Cinder", "Fennel", "Redbird",
    "Quiet", "Copper", "Fern", "Yellow", "Pebble", "Wild", "Amber", "Nettle",
)
SECOND = (
    "Kettle", "Finch", "Hearth", "Rye", "Dock", "Beech", "Lantern", "Heron",
    "Acre", "Whistle", "Meadow", "Thimble", "Kite", "Clover", "Barrel", "Fixture",
)
PLACES = (
    "Ashford", "Bellamy", "Crosby", "Dunwick", "Elmore", "Fairhaven", "Greendale", "Halstead",
    "Ironside", "Jasper", "Kenwood", "Larkspur", "Millford", "Northvale", "Oakmont", "Pembroke",
)
TRADES = (
    "Bindery", "Spoolworks", "Carton", "Freight", "Mills", "Billboard", "Host", "Tape",
    "Loom", "Press", "Timber", "Glass", "Ink", "Thread", "Crate", "Saddle",
)
STORES = tuple(f"{a} {b}" for a in FIRST for b in SECOND)
VENDORS = tuple(f"{a} {b}" for a in PLACES for b in TRADES)

MARKS = (
    "aspen", "birch", "cedar", "dogwood", "ebony", "gumwood", "holly", "ironwood",
    "juniper", "larch", "mahogany", "nutmeg", "osage", "poplar", "quince", "redwood",
    "spruce", "tamarack", "upland", "verbena", "walnut", "yarrow", "zinnia", "basil",
    "chicory", "dockleaf",
)
DESKS = (
    "controller desk", "seller ops", "books desk", "close desk", "ledger desk",
    "shop books", "merchant desk", "payout desk", "billing desk", "audit file",
)
CHANNELS = (
    "Field Cart", "Open Stall", "Lane List", "Booth Row", "Crate Mail",
    "Town Square", "Mill Listing", "Depot Counter", "Front Window", "Yard Counter",
)
CITIES = (
    "Maple Ridge", "Cedar Falls", "Bayport", "Elm Crossing", "Gold Creek",
    "Cold Spring", "Fair Meadow", "Red Bluff", "Old Orchard", "High Prairie",
)
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
PREFIXES = ("SO", "WB", "MN", "PK", "LV", "QR", "HT", "DF", "JN", "BC")
FRAC_FEES = (225, 250, 275, 325, 450, 475, 525, 550, 650, 675, 725, 875, 950, 1050, 1250, 1375, 1550)
WHOLE_FEES = (300, 400, 500, 600, 700, 800, 1000, 1200, 1500)

HEAD = (
    "Workbook MerchClose",
    "Range file SideLedger",
    "Export CashReceipts",
    "Tie-out sheets BillFolder",
    "Grid dump GridDump",
    "Books export PayoutPacket",
    "Posted detail SubledgerTie",
    "Subledger packet ApExtract",
    "Batch posting BatchPosting",
    "Statement extract StatementFold",
)
SELLER_LABELS = (
    "Seller:",
    "Merchant:",
    "Shop name:",
    "Storefront:",
    "Account name:",
    "Legal name on the file:",
    "Books name:",
    "Shop:",
    "Merchant header:",
    "Seller of record:",
)
META = (
    ("Batch", "Desk", "Channel", "Month", "Locale"),
    ("Packet", "Team", "Marketplace", "Period", "Town"),
    ("Run", "Group", "Venue", "Season", "Place"),
    ("Folder", "Unit", "Counter", "Cycle", "Site"),
    ("Book", "Crew", "Booth", "Window", "Area"),
    ("Volume", "Staff", "Outlet", "Quarter", "District"),
    ("Binder", "Pod", "Lane", "Span", "Region"),
    ("Folio", "Bench", "Row", "Turn", "Vicinity"),
    ("Docket", "Pool", "Stall", "Stretch", "Hamlet"),
    ("Jacket", "Ring", "Nook", "Tide", "Borough"),
)
PURPOSE = (
    "Spreadsheet software workbook tied to the financial accounting software close for sales, revenue, and expenses.",
    "Values from spreadsheet software and the financial accounting software for sales, revenue, and expenses.",
    "Spreadsheet software export of the financial accounting software journals for sales, revenue, and expenses.",
    "Tie-out in spreadsheet software against the financial accounting software for sales, revenue, and expenses.",
    "Spreadsheet software grid of the financial accounting software lines for sales, revenue, and expenses.",
    "Financial accounting software journals with a spreadsheet software tie-out for sales, revenue, and expenses.",
    "Financial accounting software postings copied into spreadsheet software for sales, revenue, and expenses.",
    "Financial accounting software subledgers checked in spreadsheet software for sales, revenue, and expenses.",
    "Financial accounting software batch reviewed in spreadsheet software for sales, revenue, and expenses.",
    "Financial accounting software extract laid into spreadsheet software for sales, revenue, and expenses.",
)
NOTE = (
    "Totals are not stored in this workbook.",
    "This paste has no summed column.",
    "The journal has no period total line.",
    "Sheets omit grand totals.",
    "Grid has line detail only.",
    "The ledger export stops at the lines.",
    "Subledgers do not include a rolled-up total.",
    "Posted detail has no footer sum.",
    "The batch has no control total.",
    "The statement lines are not pre-footed.",
)
ORDER_TITLES = (
    "Sheet SalesLines",
    "Range OrderGrid",
    "Journal CashReceipts",
    "Tab OrderLog",
    "Grid Orders",
    "Sales journal",
    "Subledger receipts",
    "Posted orders",
    "Batch orders",
    "Statement lines",
)
EXP_TITLES = (
    "Sheet ExpenseRegister",
    "Range BillGrid",
    "Journal Payables",
    "Tab VendorBills",
    "Grid Expenses",
    "Expense ledger",
    "Subledger bills",
    "Posted bills",
    "Batch bills",
    "Vendor folder",
)
FEE_INTROS = (
    "Named range ReferralRate",
    "Cell TakeRate",
    "Commission table row",
    "Referral cell",
    "Channel schedule cell",
    "Fee table row",
    "Plan rate cell",
    "Marketplace rate cell",
    "Payout rate cell",
    "Statement rate cell",
)
SEPS = (" | ", ", ", "; ", " / ", " -- ", " // ", " | ", "; ", ", ", " / ")
SEQUENCES = (
    ("cover", "fee", "orders", "expenses"),
    ("cover", "expenses", "orders", "fee"),
    ("cover", "orders", "fee", "expenses"),
    ("cover", "expenses", "fee", "orders"),
    ("orders", "cover", "expenses", "fee"),
    ("expenses", "cover", "fee", "orders"),
    ("orders", "fee", "expenses", "cover"),
    ("fee", "orders", "cover", "expenses"),
    ("expenses", "orders", "fee", "cover"),
    ("fee", "expenses", "orders", "cover"),
)
ORDER_LAYOUTS = (
    (("Ticket", "order_id"), ("Fulfillment", "cue"), ("Qty", "units"), ("Item USD", "price"), ("Allowance USD", "discount"), ("Freight USD", "ship")),
    (("Buyer freight", "ship"), ("Markdown USD", "discount"), ("List USD", "price"), ("Count", "units"), ("Settlement", "cue"), ("Order no", "order_id")),
    (("Ref", "order_id"), ("Units", "units"), ("List USD", "price"), ("Markdown USD", "discount"), ("Collected freight", "ship"), ("Settlement", "cue")),
    (("Settlement", "cue"), ("Ref", "order_id"), ("Collected freight", "ship"), ("Markdown USD", "discount"), ("Count", "units"), ("List USD", "price")),
    (("Order no", "order_id"), ("Settlement", "cue"), ("List USD", "price"), ("Count", "units"), ("Buyer freight", "ship"), ("Markdown USD", "discount")),
    (("Count", "units"), ("Order no", "order_id"), ("Settlement", "cue"), ("Buyer freight", "ship"), ("List USD", "price"), ("Markdown USD", "discount")),
    (("Markdown USD", "discount"), ("Buyer freight", "ship"), ("Settlement", "cue"), ("List USD", "price"), ("Order no", "order_id"), ("Count", "units")),
    (("Order no", "order_id"), ("List USD", "price"), ("Count", "units"), ("Settlement", "cue"), ("Markdown USD", "discount"), ("Buyer freight", "ship")),
    (("Buyer freight", "ship"), ("Order no", "order_id"), ("Count", "units"), ("Markdown USD", "discount"), ("Settlement", "cue"), ("List USD", "price")),
    (("Settlement", "cue"), ("List USD", "price"), ("Markdown USD", "discount"), ("Buyer freight", "ship"), ("Count", "units"), ("Order no", "order_id")),
)
EXP_LAYOUTS = (
    (("Payee", "vendor"), ("Account", "cue"), ("Signed USD", "amount")),
    (("Signed USD", "amount"), ("Account", "cue"), ("Payee", "vendor")),
    (("Account", "cue"), ("Payee", "vendor"), ("Signed USD", "amount")),
    (("Payee", "vendor"), ("Signed USD", "amount"), ("Account", "cue")),
    (("Signed USD", "amount"), ("Payee", "vendor"), ("Account", "cue")),
    (("Account", "cue"), ("Signed USD", "amount"), ("Payee", "vendor")),
    (("Vendor bill", "vendor"), ("Ledger account", "cue"), ("Signed USD", "amount")),
    (("Signed USD", "amount"), ("Ledger account", "cue"), ("Vendor bill", "vendor")),
    (("Ledger account", "cue"), ("Signed USD", "amount"), ("Vendor bill", "vendor")),
    (("Vendor bill", "vendor"), ("Signed USD", "amount"), ("Ledger account", "cue")),
)


class Draw:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def take(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest, "big")

    def randint(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)

    def choice(self, seq):
        return seq[self.take() % len(seq)]

    def sample(self, seq, k):
        pool = list(seq)
        if k > len(pool):
            raise RuntimeError("sample")
        out = []
        for _ in range(k):
            i = self.take() % len(pool)
            out.append(pool.pop(i))
        return out


def is_word_char(ch):
    return ch.isalnum() or ch == "_"


def count_phrase(text, phrase):
    if not phrase:
        return 0
    count = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return count
        before_ok = i == 0 or not is_word_char(text[i - 1])
        end = i + len(phrase)
        after_ok = end == len(text) or not is_word_char(text[end])
        if before_ok and after_ok:
            count += 1
        start = i + 1


def dumps_num(value):
    token = json.dumps(value, separators=(",", ":"))
    if "e" in token or "E" in token:
        raise RuntimeError(token)
    again = json.loads(token)
    if json.dumps(again, separators=(",", ":")) != token:
        raise RuntimeError(token)
    return token


def money_value(cents):
    sign = -1 if cents < 0 else 1
    cents = abs(int(cents))
    for _ in range(8):
        whole, frac = divmod(cents, 100)
        if frac == 0:
            raw = str(whole)
        else:
            raw = f"{whole}.{frac:02d}".rstrip("0").rstrip(".")
        if sign < 0 and raw != "0":
            raw = "-" + raw
        val = json.loads(raw)
        if dumps_num(val) == raw:
            return val
        cents += 1
    raise RuntimeError("money")


def count_number_token(text, token):
    count = 0
    start = 0
    n = len(token)
    while True:
        i = text.find(token, start)
        if i < 0:
            return count
        before = text[i - 1] if i else ""
        after = text[i + n] if i + n < len(text) else ""
        if before not in "0123456789.-" and after not in "0123456789.":
            count += 1
        start = i + 1


def count_percent(text, token, suffix):
    cand = token + suffix
    count = 0
    start = 0
    while True:
        i = text.find(cand, start)
        if i < 0:
            return count
        before = text[i - 1] if i else ""
        end = i + len(cand)
        after = text[end] if end < len(text) else ""
        before_ok = before not in "0123456789.-"
        after_ok = (not after.isalpha()) and after not in "0123456789.%"
        if before_ok and after_ok:
            count += 1
        start = i + 1


def clashes_text(a, b):
    al = a.casefold()
    bl = b.casefold()
    if al in bl or bl in al:
        return True
    return bool(set(al.split()) & set(bl.split()))


def choose_label(options, index, blocked):
    for shift in range(len(options)):
        opt = options[(index + shift) % len(options)]
        if any(clashes_text(opt, item) for item in blocked):
            continue
        return opt
    raise RuntimeError("label")


def mark_for(index):
    if index < len(MARKS):
        return MARKS[index]
    return MARKS[index % len(MARKS)] + " " + MARKS[(index // len(MARKS)) % len(MARKS)]


def is_num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def comma_glued(text):
    for i, ch in enumerate(text):
        if ch == "," and i > 0 and i + 1 < len(text):
            if text[i - 1].isdigit() and text[i + 1].isdigit():
                return True
    return False


def skeleton(text):
    chars = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append("0")
                in_digits = True
        else:
            in_digits = False
            chars.append(ch)
    return " ".join("".join(chars).split())


def fold_input(text):
    return " ".join(text.lower().split())


def id_ok(value):
    if not isinstance(value, str) or not value.startswith("v-"):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    return all(ch.isalnum() or ch == "-" for ch in rest)


def static_chrome():
    parts = []
    parts.extend(HEAD)
    parts.extend(PURPOSE)
    parts.extend(NOTE)
    parts.extend(FEE_INTROS)
    parts.extend(ORDER_TITLES)
    parts.extend(EXP_TITLES)
    parts.extend(SEPS)
    parts.extend(MONTHS)
    parts.extend(MARKS)
    parts.extend(DESKS)
    parts.extend(CHANNELS)
    parts.extend(CITIES)
    parts.extend(PREFIXES)
    parts.extend(SELLER_LABELS)
    for meta in META:
        parts.extend(meta)
    for layout in ORDER_LAYOUTS + EXP_LAYOUTS:
        parts.extend(header for header, _key in layout)
    return "\n".join(parts)


def check_static():
    groups = (
        HEAD, PURPOSE, NOTE, FEE_INTROS, ORDER_TITLES, EXP_TITLES, SEPS,
        SEQUENCES, ORDER_LAYOUTS, EXP_LAYOUTS, META, SELLER_LABELS, PREFIXES,
    )
    if any(len(group) != 10 for group in groups):
        raise RuntimeError("layouts")
    for seq in SEQUENCES:
        if set(seq) != {"cover", "fee", "orders", "expenses"}:
            raise RuntimeError("sequence")
    chrome = static_chrome()
    if any(ch.isdigit() for ch in chrome):
        raise RuntimeError("digit in chrome")
    if "  " in chrome:
        raise RuntimeError("chrome space")
    for cue in ALL_CUES:
        if cue.strip() != cue or not cue:
            raise RuntimeError("cue")
        if count_phrase(chrome, cue):
            raise RuntimeError(cue)
    for name in STORES + VENDORS:
        if not name.strip() or "  " in name or "," in name:
            raise RuntimeError(name)
        for cue in ALL_CUES:
            if count_phrase(name, cue):
                raise RuntimeError(name)


def first_status(orders, status):
    for order in orders:
        if order["status"] == status:
            return order
    raise RuntimeError(status)


def table_block(title, layout, sep, rows):
    lines = [title, sep.join(header for header, _key in layout)]
    for row in rows:
        lines.append(sep.join(row[key] for _header, key in layout))
    return "\n".join(line.rstrip() for line in lines)


def cover_block(slot, fields):
    b_lab, d_lab, c_lab, m_lab, l_lab = META[slot]
    lines = [
        HEAD[slot],
        f"{b_lab} {fields['mark']}",
        f"{d_lab} {fields['desk']}",
        f"{c_lab} {fields['channel']}",
        f"{m_lab} {fields['month']}",
        f"{l_lab} {fields['city']}",
        f"{SELLER_LABELS[slot]} {fields['store']}",
        PURPOSE[slot],
        NOTE[slot],
    ]
    return "\n".join(line.rstrip() for line in lines)


def render_case(slot, fields, disp_orders, disp_expenses, fee_shown):
    blocks = {
        "cover": cover_block(slot, fields),
        "fee": FEE_INTROS[slot] + "\n" + fee_shown,
        "orders": table_block(ORDER_TITLES[slot], ORDER_LAYOUTS[slot], SEPS[slot], disp_orders),
        "expenses": table_block(EXP_TITLES[slot], EXP_LAYOUTS[slot], SEPS[slot], disp_expenses),
    }
    return "\n\n".join(blocks[name] for name in SEQUENCES[slot]) + "\n"


def build_one(draw, index, store):
    slot = index % 10
    if slot == 5:
        n_orders, n_exp = 3, 2
    elif slot == 6:
        n_orders, n_exp = 12, 12
    else:
        n_orders = draw.randint(4, 8)
        n_exp = draw.randint(5, 9)
    cat_start = draw.randint(0, 4)
    fee_h = draw.choice(FRAC_FEES)
    whole_h = draw.choice(WHOLE_FEES)
    if slot == 9:
        chosen_fee = 0
    elif slot == 8:
        chosen_fee = whole_h
    else:
        chosen_fee = fee_h
    fee = money_value(chosen_fee)
    prefix = PREFIXES[slot]
    base = draw.randint(10000, 80000)
    order_ids = [f"{prefix}-{base + i}" for i in range(n_orders)]
    rotation = ("shipped", "refunded", "cancelled")
    shift = index % 3
    rotation = rotation[shift:] + rotation[:shift]
    vpool = [
        vendor for vendor in VENDORS
        if not clashes_text(vendor, store) and all(not clashes_text(vendor, oid) for oid in order_ids)
    ]
    vendors = draw.sample(vpool, n_exp)
    orders = []
    for i in range(n_orders):
        units = draw.randint(1, 14)
        dollars = draw.randint(8, 160)
        ending = draw.choice((0, 25, 50, 75, 95, 99))
        price_cents = dollars * 100 + ending
        line = price_cents * units
        flag = draw.randint(0, 3)
        disc_draw = draw.randint(0, line)
        discount_cents = 0 if flag == 0 else disc_draw
        ship_flag = draw.randint(0, 2)
        ship_draw = draw.randint(299, 1499)
        ship_cents = 0 if ship_flag == 0 else ship_draw
        status = rotation[i] if i < 3 else draw.choice(("shipped", "refunded", "cancelled"))
        picked = draw.choice(STATUS_CUES[status])
        cue = STATUS_CUES[status][(index + i) % 2] if i < 3 else picked
        orders.append({
            "order_id": order_ids[i],
            "status": status,
            "cue": cue,
            "units": units,
            "price_cents": price_cents,
            "discount_cents": discount_cents,
            "ship_cents": ship_cents,
        })
    expenses = []
    for i in range(n_exp):
        cat = CATS[(cat_start + i) % 5]
        picked = draw.choice(CAT_CUES[cat])
        cue = CAT_CUES[cat][(index + i) % 3] if i < 5 else picked
        expenses.append({
            "vendor": vendors[i],
            "category": cat,
            "cue": cue,
            "amount_cents": draw.randint(750, 95000),
        })
    shipped = first_status(orders, "shipped")
    refunded = first_status(orders, "refunded")
    cancelled = first_status(orders, "cancelled")
    if slot == 0:
        shipped["discount_cents"] = 0
        shipped["ship_cents"] = 0
        if refunded["discount_cents"] == 0:
            refunded["discount_cents"] = 425
        if refunded["ship_cents"] == 0:
            refunded["ship_cents"] = 640
    elif slot == 1:
        refunded["discount_cents"] = 1575
        refunded["ship_cents"] = 645
        expenses[0]["amount_cents"] = -2475
    elif slot == 2:
        cancelled["discount_cents"] = 350
        cancelled["ship_cents"] = 799
        expenses[0]["amount_cents"] = 0
    elif slot == 3:
        shipped["units"] = 36
        shipped["price_cents"] = 12875
    elif slot == 4:
        shipped["ship_cents"] = 599
        shipped["discount_cents"] = shipped["price_cents"] * shipped["units"]
    elif slot == 6:
        orders[3]["units"] = 1
        expenses[5]["vendor"] = expenses[0]["vendor"]
    elif slot == 7:
        if refunded["ship_cents"] == 0:
            refunded["ship_cents"] = 425
        if refunded["discount_cents"] == 0:
            refunded["discount_cents"] = 250
    elif slot == 9:
        for order in orders:
            order["discount_cents"] = 0
        shipped["ship_cents"] = 0
        refunded["ship_cents"] = 515
        cancelled["ship_cents"] = 880
    for order in orders:
        line = order["price_cents"] * order["units"]
        if order["discount_cents"] > line:
            order["discount_cents"] = line
        if order["discount_cents"] < 0:
            order["discount_cents"] = 0
        if order["ship_cents"] < 0:
            order["ship_cents"] = 0
        if order["units"] < 1:
            raise RuntimeError("units")
    public_orders = []
    disp_orders = []
    for order in orders:
        price = money_value(order["price_cents"])
        discount = money_value(order["discount_cents"])
        ship = money_value(order["ship_cents"])
        public_orders.append({
            "order_id": order["order_id"],
            "status": order["status"],
            "units": order["units"],
            "unit_price": price,
            "discount": discount,
            "shipping_fee": ship,
        })
        disp_orders.append({
            "order_id": order["order_id"],
            "cue": order["cue"],
            "units": dumps_num(order["units"]),
            "price": dumps_num(price),
            "discount": dumps_num(discount),
            "ship": dumps_num(ship),
            "status": order["status"],
        })
    public_expenses = []
    disp_expenses = []
    for exp in expenses:
        amount = money_value(exp["amount_cents"])
        public_expenses.append({
            "vendor": exp["vendor"],
            "category": exp["category"],
            "amount": amount,
        })
        disp_expenses.append({
            "vendor": exp["vendor"],
            "cue": exp["cue"],
            "amount": dumps_num(amount),
            "category": exp["category"],
        })
    cues_used = [order["cue"] for order in orders] + [exp["cue"] for exp in expenses]
    blocked = [store, *vendors, *order_ids, *cues_used]
    mark = choose_label((mark_for(index),) + MARKS, index, blocked)
    blocked.append(mark)
    desk = choose_label(DESKS, index, blocked)
    blocked.append(desk)
    channel = choose_label(CHANNELS, index, blocked)
    blocked.append(channel)
    city = choose_label(CITIES, index, blocked)
    blocked.append(city)
    month = choose_label(MONTHS, index, blocked)
    fields = {
        "store": store,
        "mark": mark,
        "desk": desk,
        "channel": channel,
        "city": city,
        "month": month,
    }
    fee_token = dumps_num(fee)
    if index % 2 == 0:
        fee_shown = fee_token + " percent"
    else:
        fee_shown = fee_token + "%"
    text = render_case(slot, fields, disp_orders, disp_expenses, fee_shown)
    facts = {
        "store": store,
        "platform_fee_percent": fee,
        "orders": public_orders,
        "expenses": public_expenses,
    }
    return {
        "id": f"v-{TASK_TAG}-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
        "_cues": {
            "orders": [order["cue"] for order in orders],
            "expenses": [exp["cue"] for exp in expenses],
        },
        "_fee_shown": fee_shown,
    }


def build_rows(seed, n):
    if n < 0:
        raise RuntimeError("n")
    draw = Draw(seed)
    picked = draw.sample(STORES, len(STORES))
    stores = []
    for name in picked:
        if any(clashes_text(name, prior) for prior in stores):
            continue
        stores.append(name)
        if len(stores) == n:
            break
    if len(stores) != n:
        raise RuntimeError("stores")
    return [build_one(draw, i, stores[i]) for i in range(n)]


def check_facts(facts):
    if tuple(facts.keys()) != ("store", "platform_fee_percent", "orders", "expenses"):
        raise SystemExit("facts keys")
    if not isinstance(facts["store"], str) or not facts["store"].strip():
        raise SystemExit("store")
    if not is_num(facts["platform_fee_percent"]):
        raise SystemExit("fee type")
    orders = facts["orders"]
    expenses = facts["expenses"]
    if not isinstance(orders, list) or not 3 <= len(orders) <= 12:
        raise SystemExit("orders")
    if not isinstance(expenses, list) or not 2 <= len(expenses) <= 12:
        raise SystemExit("expenses")
    order_keys = ("order_id", "status", "units", "unit_price", "discount", "shipping_fee")
    for order in orders:
        if tuple(order.keys()) != order_keys:
            raise SystemExit("order keys")
        if not isinstance(order["order_id"], str) or not order["order_id"].strip():
            raise SystemExit("order id")
        if order["status"] not in STATUS_CUES:
            raise SystemExit("status")
        if not isinstance(order["units"], int) or isinstance(order["units"], bool) or order["units"] < 1:
            raise SystemExit("units")
        for key in ("unit_price", "discount", "shipping_fee"):
            if not is_num(order[key]):
                raise SystemExit(key)
    exp_keys = ("vendor", "category", "amount")
    for exp in expenses:
        if tuple(exp.keys()) != exp_keys:
            raise SystemExit("exp keys")
        if not isinstance(exp["vendor"], str) or not exp["vendor"].strip():
            raise SystemExit("vendor")
        if exp["category"] not in CAT_CUES:
            raise SystemExit("category")
        if not is_num(exp["amount"]):
            raise SystemExit("amount")


def validate(rows, n):
    if len(rows) != n:
        raise SystemExit("count")
    seen_ids = set()
    seen_inputs = set()
    skeletons = {}
    statuses = set()
    categories = set()
    percent_styles = set()
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts", "_cues", "_fee_shown"}:
            raise SystemExit("row keys")
        if "expected" in row:
            raise SystemExit("row")
        if row["sample_no"] != SAMPLE_NO or not isinstance(row["sample_no"], int):
            raise SystemExit("sample")
        if not id_ok(row["id"]) or row["id"] in seen_ids:
            raise SystemExit("id")
        seen_ids.add(row["id"])
        text = row["input"]
        if not isinstance(text, str) or "  " in text or "\t" in text or comma_glued(text):
            raise SystemExit("input shape")
        if text.count("\n") < 8 or len(text) < 200:
            raise SystemExit("short")
        folded = fold_input(text)
        if folded in seen_inputs:
            raise SystemExit("duplicate input")
        seen_inputs.add(folded)
        sk = skeleton(text)
        skeletons[sk] = skeletons.get(sk, 0) + 1
        facts = row["facts"]
        check_facts(facts)
        for word in ("shipped", "refunded", "cancelled", "cost_of_goods", "shipping_postage", "platform_fee_percent", "unit_price", "shipping_fee", "order_id"):
            if count_phrase(text, word):
                raise SystemExit("schema leak")
        phrase_need = {}
        number_need = {}

        def add_phrase(phrase, k=1):
            phrase_need[phrase] = phrase_need.get(phrase, 0) + k

        def add_number(value, k=1):
            token = dumps_num(value)
            number_need[token] = number_need.get(token, 0) + k
            if value < 0 and not (token.startswith("-") and token[1:2].isdigit()):
                raise SystemExit("sign")

        add_phrase(facts["store"])
        add_number(facts["platform_fee_percent"])
        fee_token = dumps_num(facts["platform_fee_percent"])
        if row["_fee_shown"] not in (fee_token + "%", fee_token + " percent"):
            raise SystemExit("fee form")
        if count_percent(text, fee_token, "%"):
            percent_styles.add("%")
        if count_percent(text, fee_token, " percent"):
            percent_styles.add("word")
        if count_percent(text, fee_token, "%") + count_percent(text, fee_token, " percent") < 1:
            raise SystemExit("percent")
        cues = row["_cues"]
        if len(cues["orders"]) != len(facts["orders"]) or len(cues["expenses"]) != len(facts["expenses"]):
            raise SystemExit("cues")
        for order, cue in zip(facts["orders"], cues["orders"]):
            if cue not in STATUS_CUES[order["status"]]:
                raise SystemExit("order cue")
            add_phrase(order["order_id"])
            add_phrase(cue)
            add_number(order["units"])
            add_number(order["unit_price"])
            add_number(order["discount"])
            add_number(order["shipping_fee"])
            statuses.add(order["status"])
        for exp, cue in zip(facts["expenses"], cues["expenses"]):
            if cue not in CAT_CUES[exp["category"]]:
                raise SystemExit("exp cue")
            add_phrase(exp["vendor"])
            add_phrase(cue)
            add_number(exp["amount"])
            categories.add(exp["category"])
        for phrase, need in phrase_need.items():
            if count_phrase(text, phrase) < need:
                raise SystemExit("missing phrase")
        for token, need in number_need.items():
            if count_number_token(text, token) < need:
                raise SystemExit("missing number")
    if n >= 1 and statuses != set(STATUS_CUES):
        raise SystemExit("status variety")
    if n >= 1 and categories != set(CAT_CUES):
        raise SystemExit("category variety")
    if n >= 2 and percent_styles != {"%", "word"}:
        raise SystemExit("percent variety")
    if n >= 2:
        for count in skeletons.values():
            if count > n / 2:
                raise SystemExit("wording variety")


def public_row(row):
    return {
        "id": row["id"],
        "sample_no": row["sample_no"],
        "input": row["input"],
        "facts": row["facts"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True, dest="per_task")
    args = parser.parse_args()
    check_static()
    built = build_rows(args.seed, args.per_task)
    validate(built, args.per_task)
    for row in built:
        print(json.dumps(public_row(row), ensure_ascii=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
