import argparse
import hashlib
import json
import sys

SAMPLE_NO = 151

STORES = [
    ("Bramble Goods", "BG"),
    ("Quill Harbor", "QH"),
    ("Plover Depot", "PD"),
    ("Yellowfinch Supply", "YF"),
    ("Marlow Ridge", "MR"),
    ("Kettle Twine", "KT"),
    ("Sable Post", "SP"),
    ("Finch Barrel", "FB"),
    ("Rowan Glass", "RG"),
    ("Driftwood Mercantile", "DM"),
]
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
BUYERS = ["Nell", "Hugo", "Imani", "Ruth", "Pavel", "Cora", "Felix", "Noor", "Leah", "Otto", "Willa", "Soren"]
CITIES = ["Tulsa", "Boise", "Duluth", "Reno", "Akron", "Provo", "Bend", "Mesa", "Erie", "Lima"]
ITEMS = [
    "linen tote", "ceramic mug", "wool scarf", "beeswax candle", "oak tray", "cotton apron",
    "glass jar", "tin kettle", "paper journal", "cedar soap", "brass hook", "maple board",
]
STATUS_CUES = {
    "shipped": ["shipped", "delivered", "fulfilled", "completed"],
    "refunded": ["refunded", "returned", "money back"],
    "cancelled": ["cancelled", "canceled", "voided"],
}
CAT_CUES = {
    "inventory": ["wholesale stock", "inventory", "product purchase", "supplier invoice"],
    "shipping": ["postage", "shipping labels", "courier", "packaging", "shipping"],
    "advertising": ["ads", "advertising", "ad spend", "marketing"],
    "software": ["software", "app subscription", "accounting tool", "plugin"],
    "platform_fees": ["platform fee", "marketplace fee", "listing fee", "commission", "store plan"],
    "other": ["other", "miscellaneous", "office", "bank charge"],
}
VENDORS = {
    "inventory": ["Heddle Supply", "Northglass Mills", "Umber Trade", "Field Barrel Co"],
    "shipping": ["Ribbon Post", "Lane Marker", "Crate Knot", "Harbor Parcel"],
    "advertising": ["Brightboard", "Poster Alley", "Signal Yard", "Hornbill Media"],
    "software": ["Nimble Ledger", "Rowan Sheets", "Quill Apps", "Bindery Tools"],
    "platform_fees": ["Stall Rent Co", "Market Desk", "Booth Banner", "Aisle Rent"],
    "other": ["Civic Teller", "Paper Pin Co", "Lamp Ledger", "North Stair Desk"],
}
STATUS_PLAN = [
    ["shipped", "refunded", "cancelled", "shipped"],
    ["shipped", "shipped", "refunded", "cancelled", "refunded"],
    ["shipped", "cancelled", "refunded"],
    ["shipped", "shipped", "shipped", "shipped"],
    ["shipped", "shipped", "refunded", "cancelled"],
    ["refunded", "shipped", "cancelled", "shipped", "refunded", "shipped"],
    ["refunded", "shipped", "cancelled"],
    ["shipped", "cancelled", "refunded", "shipped"],
    ["shipped", "cancelled"],
    ["cancelled", "shipped", "refunded", "shipped", "cancelled"],
]
DISC_PLAN = [
    [10, 0, 5, 15],
    [0, 0, 20, 8, 12.5],
    [15, 0, 8],
    [0, 0, 0, 0],
    [100, 0, 10, 5],
    [2.5, 0, 7.5, 12.5, 5, 0],
    [0, 25, 10],
    [5, 0, 15, 2.5],
    [0, 50],
    [6.25, 0, 10, 0, 33],
]
CAT_PLAN = [
    ["inventory", "shipping", "advertising", "software"],
    ["inventory", "shipping", "advertising", "software", "platform_fees", "other"],
    ["inventory", "inventory", "shipping"],
    ["shipping", "advertising", "other"],
    ["platform_fees", "software", "advertising"],
    ["advertising", "advertising", "inventory", "shipping", "software"],
    ["other", "inventory", "platform_fees"],
    ["inventory"],
    ["platform_fees", "shipping", "advertising", "other"],
    ["software", "inventory", "shipping", "platform_fees", "advertising"],
]
FEE_PLAN = [2.9, 3, 2.75, 0, 4.5, 1.5, 3.5, 2.2, 5, 1.9]
ASKS = [
    "Online shop spreadsheet export. Calculate revenue, sales, and expenses.",
    "Online shop accounting journal. Calculate sales, calculate revenue, and calculate expenses.",
    "Online shop workbook for the monthly close. Calculate revenue, sales, and expenses from the sheet rows.",
    "Online shop close memo. Calculate revenue, sales, and expenses from the cart lines and the bills.",
    "Online shop column ledger printed from the spreadsheet. Calculate sales and revenue from the cart columns, and calculate expenses from the cash columns.",
    "Online shop outline packet for the bookkeeper. Calculate revenue, sales, and expenses, including the payment processor withhold.",
    "Online shop arrow dump of the cart file and the cash book. Calculate revenue, sales, and expenses.",
    "Online shop payables packet placed ahead of the cart file. Calculate expenses, sales, and revenue from both parts.",
    "Online shop ruler sheet from the accounting workbook. Calculate revenue, sales, and expenses for the period.",
    "Online shop clause letter from the accountant. Calculate sales, revenue, and expenses as the books require.",
]
FEE_BEFORE = [
    "Payment processor withhold, kept outside the cash book: ",
    "Payment processor addendum sets the withhold at ",
    "Payment processor row, excluded from the cash sheet, reads ",
    "Payment processor note in the close memo: withhold ",
    "Payment processor footnote for the revenue work: ",
    "Payment processor box at the top of the packet: ",
    "Payment processor arrow, separate from the cash dump: ",
    "Payment processor line between the two parts: ",
    "Payment processor ruler footnote: ",
    "Payment processor clause, outside the cash clauses: ",
]
FEE_AFTER = [
    " of gross sales.",
    " of gross sales, and that withhold is not a cash book row.",
    " of gross sales.",
    " of gross sales, outside the bills.",
    " of gross sales.",
    " of gross sales, not a cash line.",
    " of gross sales.",
    " of gross sales.",
    " of gross sales.",
    " of gross sales.",
]


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def u(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], "big")

    def ri(self, low, high):
        return low + self.u() % (high - low + 1)

    def ch(self, options):
        return options[self.u() % len(options)]


def as_money(cents):
    neg = cents < 0
    whole, frac = divmod(abs(cents), 100)
    number = whole if frac == 0 else float(f"{whole}.{frac:02d}")
    return -number if neg else number


def show_money(cents, comma, dollar):
    neg = cents < 0
    whole, frac = divmod(abs(cents), 100)
    digits = str(whole)
    if comma and whole >= 1000:
        parts = []
        while digits:
            parts.append(digits[-3:])
            digits = digits[:-3]
        digits = ",".join(reversed(parts))
    body = digits + "." + f"{frac:02d}"
    if neg:
        return "-" + body
    if dollar:
        return "$" + body
    return body


def show_pct(value, words):
    if isinstance(value, int):
        core = str(value)
    else:
        core = format(value, ".2f").rstrip("0").rstrip(".")
    if words:
        return core + " percent"
    return core + "%"


def csv_line(cells):
    quoted = []
    for cell in cells:
        quoted.append('"' + cell + '"')
    return ",".join(quoted)


def render_csv(ctx):
    lines = [
        ctx["store"] + " quoted cart sheet",
        ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        ctx["fee_line"],
        "Cart sheet",
        csv_line(["ticket", "buyer", "city", "item", "day", "pieces", "each", "coupon", "mark"]),
    ]
    for o in ctx["orders"]:
        lines.append(csv_line([
            o["order_id"], o["buyer"], o["city"], o["item"], str(o["day"]),
            str(o["quantity"]), o["each"], o["coupon"], o["mark"],
        ]))
    lines.append("Cash sheet")
    lines.append(csv_line(["bill", "payee", "day", "booked", "dollars"]))
    for e in ctx["expenses"]:
        lines.append(csv_line([
            str(e["bill"]), e["vendor"], str(e["day"]), e["cue"], e["dollars"],
        ]))
    lines.append("Picker comment: box was scuffed, still sent.")
    return "\n".join(lines)


def render_journal(ctx):
    lines = [
        ctx["store"] + " general journal",
        ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        ctx["fee_line"],
        "Cart activity",
    ]
    for o in ctx["orders"]:
        lines.append("----")
        lines.append("Ticket " + o["order_id"])
        lines.append("Buyer " + o["buyer"] + " in " + o["city"])
        lines.append("Item " + o["item"])
        lines.append("Dated " + ctx["month"] + " " + str(o["day"]))
        lines.append("Pieces " + str(o["quantity"]))
        lines.append("Each " + o["each"])
        lines.append("Coupon " + o["coupon"])
        lines.append("Mark " + o["mark"])
    lines.append("----")
    lines.append("Cash book")
    for e in ctx["expenses"]:
        lines.append("----")
        lines.append("Bill " + str(e["bill"]))
        lines.append("Payee " + e["vendor"])
        lines.append("Dated " + ctx["month"] + " " + str(e["day"]))
        lines.append("Booked " + e["cue"])
        lines.append("Dollars " + e["dollars"])
    return "\n".join(lines)


def render_rows(ctx):
    lines = [
        "Workbook " + ctx["store"],
        ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        ctx["fee_line"],
        "Sheet Cart",
    ]
    for n, o in enumerate(ctx["orders"], start=2):
        lines.append(" // ".join([
            "R" + str(n),
            "ticket " + o["order_id"],
            "mark " + o["mark"],
            "coupon " + o["coupon"],
            "each " + o["each"],
            "pieces " + str(o["quantity"]),
            o["buyer"],
            o["city"],
            o["item"],
            ctx["month"] + " " + str(o["day"]),
        ]))
    lines.append("Sheet Cash")
    for n, e in enumerate(ctx["expenses"], start=2):
        lines.append(" // ".join([
            "C" + str(n),
            "bill " + str(e["bill"]),
            "payee " + e["vendor"],
            "booked " + e["cue"],
            "dollars " + e["dollars"],
            ctx["month"] + " " + str(e["day"]),
        ]))
    return "\n".join(lines)


def render_memo(ctx):
    cart = []
    for o in ctx["orders"]:
        cart.append(
            o["buyer"] + " in " + o["city"] + " took " + str(o["quantity"])
            + " pieces of " + o["item"] + " on ticket " + o["order_id"]
            + " dated " + ctx["month"] + " " + str(o["day"])
            + " at " + o["each"] + " each, coupon " + o["coupon"]
            + ", warehouse mark " + o["mark"] + "."
        )
    bills = []
    for e in ctx["expenses"]:
        bills.append(
            "Bill " + str(e["bill"]) + " from " + e["vendor"]
            + " dated " + ctx["month"] + " " + str(e["day"])
            + " booked " + e["cue"] + " dollars " + e["dollars"] + "."
        )
    parts = [
        ctx["store"] + " close memo for " + ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        "Cart lines follow in print order. " + " ".join(cart),
        "Bills follow in print order. " + " ".join(bills),
        ctx["fee_line"],
        "Picker comment: tape was loose, still packed.",
    ]
    return "\n\n".join(parts)


def render_tilde(ctx):
    lines = [
        ctx["store"] + " column ledger",
        ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        "Cart columns are mark, coupon, each, pieces, ticket, buyer, city, item, day.",
    ]
    for o in ctx["orders"]:
        lines.append(" ~ ".join([
            o["mark"], o["coupon"], o["each"], str(o["quantity"]),
            o["order_id"], o["buyer"], o["city"], o["item"],
            ctx["month"] + " " + str(o["day"]),
        ]))
    lines.append("Cash columns are dollars, booked, payee, bill, day.")
    for e in ctx["expenses"]:
        lines.append(" ~ ".join([
            e["dollars"], e["cue"], e["vendor"], str(e["bill"]),
            ctx["month"] + " " + str(e["day"]),
        ]))
    lines.append(ctx["fee_line"])
    return "\n".join(lines)


def render_outline(ctx):
    lines = [
        "Outline packet",
        ctx["store"],
        ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        ctx["fee_line"],
        "Cart",
    ]
    for o in ctx["orders"]:
        lines.append("* " + o["order_id"])
        lines.append("  buyer " + o["buyer"])
        lines.append("  city " + o["city"])
        lines.append("  item " + o["item"])
        lines.append("  day " + ctx["month"] + " " + str(o["day"]))
        lines.append("  mark " + o["mark"])
        lines.append("  coupon " + o["coupon"])
        lines.append("  each " + o["each"])
        lines.append("  pieces " + str(o["quantity"]))
    lines.append("Bills")
    for e in ctx["expenses"]:
        lines.append("* bill " + str(e["bill"]))
        lines.append("  payee " + e["vendor"])
        lines.append("  day " + ctx["month"] + " " + str(e["day"]))
        lines.append("  booked " + e["cue"])
        lines.append("  dollars " + e["dollars"])
    return "\n".join(lines)


def render_arrows(ctx):
    lines = [
        "Arrow dump " + ctx["store"] + " " + ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        "Cart",
    ]
    for o in ctx["orders"]:
        lines.append(" -> ".join([
            o["item"],
            o["city"],
            o["buyer"],
            ctx["month"] + " " + str(o["day"]),
            o["mark"],
            o["coupon"],
            o["each"],
            str(o["quantity"]) + " pieces",
            o["order_id"],
        ]))
    lines.append("Cash")
    for e in ctx["expenses"]:
        lines.append(" -> ".join([
            e["cue"],
            e["dollars"],
            e["vendor"],
            "bill " + str(e["bill"]),
            ctx["month"] + " " + str(e["day"]),
        ]))
    lines.append(ctx["fee_line"])
    return "\n".join(lines)


def render_payables(ctx):
    lines = [
        ctx["store"] + " payables packet",
        ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        "Part A cash book",
    ]
    for e in ctx["expenses"]:
        lines.append(" / ".join([
            e["vendor"],
            e["cue"],
            e["dollars"],
            "bill " + str(e["bill"]),
            ctx["month"] + " " + str(e["day"]),
        ]))
    lines.append("Part B cart file")
    lines.append(ctx["fee_line"])
    for o in ctx["orders"]:
        lines.append(" / ".join([
            o["order_id"],
            str(o["quantity"]) + " pieces",
            o["each"],
            "coupon " + o["coupon"],
            o["mark"],
            o["buyer"],
            o["city"],
            o["item"],
            ctx["month"] + " " + str(o["day"]),
        ]))
    return "\n".join(lines)


def render_ruler(ctx):
    lines = [
        "Ruler sheet " + ctx["store"],
        ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        "Cart header: mark, coupon, each, pieces, ticket, buyer, city, item, day.",
    ]
    for o in ctx["orders"]:
        lines.append(" ".join([
            o["mark"], o["coupon"], o["each"], str(o["quantity"]),
            o["order_id"], o["buyer"], o["city"], o["item"],
            ctx["month"], str(o["day"]),
        ]))
    lines.append("Cash header: dollars, booked, payee, bill, day.")
    for e in ctx["expenses"]:
        lines.append(" ".join([
            e["dollars"], e["cue"], e["vendor"], str(e["bill"]),
            ctx["month"], str(e["day"]),
        ]))
    lines.append(ctx["fee_line"])
    return "\n".join(lines)


def render_clauses(ctx):
    lines = [
        "Clause letter",
        ctx["store"] + " " + ctx["month"] + " " + str(ctx["year"]),
        ctx["ask"],
        "Clause A. Cart activity in print order.",
    ]
    for n, o in enumerate(ctx["orders"], start=1):
        lines.append(
            "Clause A" + str(n) + ". Ticket " + o["order_id"] + ", " + o["buyer"]
            + " of " + o["city"] + ", item " + o["item"] + ", dated "
            + ctx["month"] + " " + str(o["day"]) + ", " + str(o["quantity"])
            + " pieces, each " + o["each"] + ", coupon " + o["coupon"]
            + ", mark " + o["mark"] + "."
        )
    lines.append("Clause B. Cash book in print order.")
    for n, e in enumerate(ctx["expenses"], start=1):
        lines.append(
            "Clause B" + str(n) + ". Payee " + e["vendor"] + ", booked " + e["cue"]
            + ", dollars " + e["dollars"] + ", bill " + str(e["bill"])
            + ", day " + str(e["day"]) + " " + ctx["month"] + "."
        )
    lines.append(ctx["fee_line"])
    return "\n".join(lines)


RENDERS = [
    render_csv,
    render_journal,
    render_rows,
    render_memo,
    render_tilde,
    render_outline,
    render_arrows,
    render_payables,
    render_ruler,
    render_clauses,
]


def price_cents(bag, kind):
    if kind == "big":
        return bag.ri(125000, 450000)
    if kind == "small":
        return bag.ri(99, 499)
    cents = bag.ri(500, 12500)
    if bag.ri(0, 4) == 0:
        cents = (cents // 100) * 100
        if cents < 500:
            cents = 500
    return cents


def piece_count(bag, kind):
    if kind == "high":
        return bag.ri(18, 36)
    if kind == "one":
        return 1
    return bag.ri(1, 9)


def expense_cents(bag, category, negative):
    ranges = {
        "inventory": (8000, 250000),
        "shipping": (400, 8000),
        "advertising": (1500, 40000),
        "software": (500, 8000),
        "platform_fees": (400, 12000),
        "other": (300, 9000),
    }
    low, high = ranges[category]
    cents = bag.ri(low, high)
    if negative:
        cents = -cents
    return cents


def build_row(bag, seed, index):
    slot = index % 10
    store, prefix = STORES[bag.ri(0, len(STORES) - 1)]
    month = MONTHS[bag.ri(0, 11)]
    year = bag.ri(2023, 2026)
    words = slot % 2 == 1
    dollar = slot % 2 == 0
    comma = slot % 3 == 0
    statuses = STATUS_PLAN[slot]
    discounts = DISC_PLAN[slot]
    categories = CAT_PLAN[slot]
    fee = FEE_PLAN[slot]
    fact_orders = []
    view_orders = []
    number = 10000 + bag.ri(0, 80000)
    used = set()
    for j, status in enumerate(statuses):
        number += bag.ri(1, 17)
        if number > 99999:
            number = 10000 + (number % 70000)
        while number in used or number < 10000:
            number += 1
            if number > 99999:
                number = 10000
        used.add(number)
        if slot == 8 and j == 1:
            kind = "big"
        elif slot == 2 and j == 0:
            kind = "small"
        else:
            kind = "norm"
        if slot == 7 and j == 0:
            pieces_kind = "high"
        elif slot == 5 and j == 1:
            pieces_kind = "one"
        else:
            pieces_kind = "norm"
        cents = price_cents(bag, kind)
        qty = piece_count(bag, pieces_kind)
        disc = discounts[j]
        cues = STATUS_CUES[status]
        cue = cues[(index + j) % len(cues)]
        order_id = prefix + "-" + f"{number:05d}"
        fact_orders.append({
            "order_id": order_id,
            "quantity": qty,
            "unit_price": as_money(cents),
            "discount_percent": disc,
            "status": status,
        })
        view_orders.append({
            "order_id": order_id,
            "quantity": qty,
            "each": show_money(cents, comma, dollar),
            "coupon": show_pct(disc, words),
            "mark": cue,
            "buyer": bag.ch(BUYERS),
            "city": bag.ch(CITIES),
            "item": bag.ch(ITEMS),
            "day": bag.ri(1, 27),
        })
    fact_expenses = []
    view_expenses = []
    bill = 10000 + bag.ri(0, 80000)
    for k, category in enumerate(categories):
        bill += bag.ri(1, 13)
        if bill > 99999:
            bill = 10000 + (bill % 50000)
        negative = slot == 6 and k == 0
        cents = expense_cents(bag, category, negative)
        cues = CAT_CUES[category]
        cue = cues[(index + k) % len(cues)]
        fact_expenses.append({"category": category, "amount": as_money(cents)})
        view_expenses.append({
            "bill": bill,
            "vendor": bag.ch(VENDORS[category]),
            "cue": cue,
            "dollars": show_money(cents, comma, dollar),
            "day": bag.ri(1, 27),
        })
    pct = show_pct(fee, words)
    ctx = {
        "store": store,
        "month": month,
        "year": year,
        "ask": ASKS[slot],
        "fee_line": FEE_BEFORE[slot] + pct + FEE_AFTER[slot],
        "orders": view_orders,
        "expenses": view_expenses,
    }
    tag = hashlib.sha256(f"{seed}-{index}".encode()).hexdigest()[:8]
    return {
        "id": "v-" + tag + "-" + f"{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": RENDERS[slot](ctx),
        "facts": {
            "orders": fact_orders,
            "processing_fee_percent": fee,
            "expenses": fact_expenses,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    bag = Bag(args.seed)
    for index in range(args.per_task):
        row = build_row(bag, args.seed, index)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
