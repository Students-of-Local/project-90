import argparse
import hashlib
import json

FIRST = ["Harbor", "Juniper", "Maple", "Copper", "Willow", "Summit", "Ember", "Lantern", "Prairie", "Cobalt", "Saffron", "Tidewater", "Birch", "Granite", "Meadow", "Orchid"]
SECOND = ["Lane", "Ridge", "Row", "Hollow", "Point", "Street", "Creek", "Field", "Corner", "Bay", "Hill", "Yard"]
SUFFIX = ["Books", "Goods", "Supply Co", "Mercantile", "Outfitters", "Shop", "Crafts", "Gear", "Pantry", "Studio", "Wares"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
PREFIX = ["A-", "WS-", "ORD-", "SO-", "B-", "EM-"]

VENDORS = {
    "cost_of_goods": ["Dockside Wholesale", "Page Turner Distributors", "Northfield Trading", "Bluebird Imports", "Cedar Mill Supply", "Tallgrass Wholesale"],
    "shipping_postage": ["QuickPost", "FleetParcel", "SwiftLabel", "RoadRunner Freight", "Parcelo"],
    "advertising": ["AdBeam", "ShoutOut", "ClickHarbor", "PromoPulse", "BrightFeed"],
    "software": ["LedgerLite", "CartCloud", "TallyBooks", "StoreStack", "SheetWorks"],
    "other": ["BoxMart", "Penny Office", "PackRight", "Wrapwell", "Kraft Corner"],
}
CUES = {
    "cost_of_goods": ["COGS", "Inventory purchase", "Wholesale stock"],
    "shipping_postage": ["Postage", "Shipping labels", "Carrier charges"],
    "advertising": ["Ads", "Advertising", "Social promo"],
    "software": ["Software", "Subscription", "Accounting app"],
    "other": ["Packaging", "Office supplies", "Misc"],
}
STATUS_CUES = {
    "shipped": ["Shipped", "Delivered"],
    "refunded": ["Refunded", "Returned"],
    "cancelled": ["Cancelled", "Canceled"],
}
CATS = ["cost_of_goods", "shipping_postage", "advertising", "software", "other"]
CAT_W = [4, 3, 2, 1, 2]
FEES = [2.9, 3.5, 5.0, 6.5, 8.0, 10.0, 12.5, 15.0, 6.0, 9.5]
SHIPS = [0, 0, 399, 499, 550, 650, 895, 1200]


class G:
    def __init__(self, seed, row):
        self.seed = seed
        self.base = 151 * 100000 + row * 1000
        self.k = 0

    def r(self, n):
        self.k += 1
        h = hashlib.sha256(f"{self.seed}-{self.base + self.k}".encode()).digest()
        return int.from_bytes(h[:8], "big") % max(1, n)

    def pick(self, lst):
        return lst[self.r(len(lst))]


def money(cents, comma, dollar):
    x = cents / 100.0
    s = f"{x:,.2f}" if (comma and x >= 1000) else f"{x:.2f}"
    return ("$" + s) if dollar else s


def build(seed, row):
    g = G(seed, row)
    store = f"{g.pick(FIRST)} {g.pick(SECOND)} {g.pick(SUFFIX)}"
    month = g.pick(MONTHS)
    fee = g.pick(FEES)
    big = (row + seed) % 3 == 0
    loss = (row + seed) % 5 == 0
    n_orders = 3 + g.r(10)
    n_exp = 2 + g.r(11)
    prefix = g.pick(PREFIX)
    num = 100 + g.r(9000)
    comma_ok = g.r(2) == 0
    dollar = g.r(2) == 0
    otpl = g.r(3)
    etpl = g.r(3)
    qty_word = g.pick(["Qty", "Units"]) if otpl == 0 else g.pick(["qty", "units"])

    orders = []  # (fact dict, cents tuple, status cue)
    for i in range(n_orders):
        num += 1 + g.r(7)
        oid = f"{prefix}{num}"
        if i == 0:
            st = "shipped"
        else:
            v = g.r(20)
            st = "shipped" if v < 11 else ("refunded" if v < 16 else "cancelled")
        cue = g.pick(STATUS_CUES[st])
        if big:
            price = 15000 + g.r(135000)
            units = 1 + g.r(6)
        else:
            price = 399 + g.r(9600)
            if g.r(3) == 0:
                price = (price // 100) * 100 + g.pick([0, 50, 99])
            units = 1 + g.r(9)
            if g.r(6) == 0:
                units = 10 + g.r(21)
        if g.r(2) == 0:
            disc = 0
        else:
            line = units * price
            disc = (g.r(max(1, line // 5)) // 50) * 50
        ship = g.pick(SHIPS)
        orders.append((oid, st, cue, units, price, disc, ship))

    exps = []
    for i in range(n_exp):
        if i == 0:
            cat = "cost_of_goods"
        else:
            tot = sum(CAT_W)
            v = g.r(tot)
            cat = CATS[-1]
            acc = 0
            for c, w in zip(CATS, CAT_W):
                acc += w
                if v < acc:
                    cat = c
                    break
        vendor = g.pick(VENDORS[cat])
        cue = g.pick(CUES[cat])
        if big:
            amt = 20000 + g.r(580000)
        else:
            amt = 300 + g.r(39700)
        if loss:
            amt *= 3
        exps.append((vendor, cat, cue, amt))

    # ---- render orders
    olines = []
    if otpl == 0:
        olines.append(f"| Order | Status | {qty_word} | Unit price | Discount | Shipping charged |")
        for (oid, st, cue, u, p, d, s) in orders:
            olines.append(f"| {oid} | {cue} | {u} | {money(p, comma_ok, dollar)} | {money(d, comma_ok, dollar)} | {money(s, comma_ok, dollar)} |")
    elif otpl == 1:
        olines.append("order_id, status, units, unit_price, discount, shipping_fee")
        for (oid, st, cue, u, p, d, s) in orders:
            olines.append(f"{oid}, {cue}, {u}, {money(p, False, False)}, {money(d, False, False)}, {money(s, False, False)}")
    else:
        for (oid, st, cue, u, p, d, s) in orders:
            if qty_word == "qty":
                olines.append(f"{oid} / {cue} / qty {u} / {money(p, comma_ok, True)} ea / disc {money(d, comma_ok, True)} / ship {money(s, comma_ok, True)}")
            else:
                olines.append(f"{oid}: {cue} - {u} units at {money(p, comma_ok, True)} each, less {money(d, comma_ok, True)} discount, {money(s, comma_ok, True)} shipping billed")

    elines = []
    if etpl == 0:
        elines.append("| Vendor | Category | Amount |")
        for (v, c, cue, a) in exps:
            elines.append(f"| {v} | {cue} | {money(a, comma_ok, dollar)} |")
    elif etpl == 1:
        for (v, c, cue, a) in exps:
            elines.append(f"Paid {money(a, comma_ok, True)} to {v} ({cue})")
    else:
        elines.append("vendor, category, amount paid")
        for (v, c, cue, a) in exps:
            elines.append(f"{v}, {cue}, {money(a, False, False)}")

    fee_s = f"{fee:g}"
    fee_line = g.pick([
        f"Marketplace fee: {fee_s}% of net sales.",
        f"The marketplace takes {fee_s} percent of net sales.",
        f"Platform fee rate {fee_s}%, charged on net sales.",
    ])
    istyle = g.r(4)
    if istyle == 0:
        intro = f"{store} - {month} order export and expense ledger"
    elif istyle == 1:
        intro = f"{store}\nSales export, {month}"
    elif istyle == 2:
        intro = f"Month-end bookkeeping for {store} ({month}). The cart export and my expense sheet follow."
    else:
        intro = f"Report header: {store}. Period: {month}."
    ask = g.pick([
        "",
        "Need gross sales, refunds, net sales, revenue, expenses and net profit.",
        "Please work out the month's totals from this.",
    ])
    fee_first = g.r(2) == 0
    parts = [intro]
    if fee_first:
        parts.append(fee_line)
    parts.append(g.pick(["ORDER EXPORT", "Sales export", "Orders"]))
    parts.append("\n".join(olines))
    parts.append(g.pick(["EXPENSE LEDGER", "Expenses paid this month", "Ledger"]))
    parts.append("\n".join(elines))
    if not fee_first:
        parts.append(fee_line)
    if ask:
        parts.append(ask)
    text = "\n".join(parts)

    facts = {
        "store": store,
        "platform_fee_percent": fee,
        "orders": [
            {"order_id": oid, "status": st, "units": u, "unit_price": round(p / 100.0, 2),
             "discount": round(d / 100.0, 2), "shipping_fee": round(s / 100.0, 2)}
            for (oid, st, cue, u, p, d, s) in orders
        ],
        "expenses": [
            {"vendor": v, "category": c, "amount": round(a / 100.0, 2)}
            for (v, c, cue, a) in exps
        ],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for row in range(a.per_task):
        text, facts = build(a.seed, row)
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            bump += 1
            text, facts = build(a.seed + 1000 * bump, row)
            key = " ".join(text.lower().split())
        seen.add(key)
        print(json.dumps({"id": f"d-s{a.seed}-t151-{row:02d}", "sample_no": 151,
                          "input": text, "facts": facts}))


if __name__ == "__main__":
    main()
