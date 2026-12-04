import argparse
import hashlib
import json

STORES = [("Hearth Stitch Studio", "HS"), ("Northwind Goods", "NW"), ("Kilnbrook Pottery", "KB"),
          ("Otter Lane Toys", "OL"), ("Lumen Mart", "LM"), ("Cedar Row Tea", "CR"),
          ("Pixel Tonic", "PT"), ("Tamarack Outfitters", "TO")]
FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Wei", "Aisha", "Jonas", "Lucia", "Omar", "Sofia", "Kenji"]
LAST = ["Ortiz", "Bell", "Nair", "Novak", "Reyes", "Chen", "Hassan", "Berg", "Costa", "Aziz", "Lind", "Mori"]
CITIES = ["Tulsa", "Raleigh", "Fresno", "Duluth", "Boise", "Albany", "Reno", "Dayton", "Mesa", "Salem"]
SKUP = ["MUG", "TEA", "CND", "TOY", "BAG", "LMP", "SOA"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
CATS = ["inventory", "shipping", "advertising", "software", "platform_fees", "other"]
CUES = {
    "inventory": ["wholesale stock", "inventory", "product purchase", "supplier invoice"],
    "shipping": ["postage", "shipping labels", "courier", "packaging", "shipping"],
    "advertising": ["ads", "advertising", "ad spend", "marketing"],
    "software": ["software", "app subscription", "accounting tool", "plugin"],
    "platform_fees": ["platform fee", "marketplace fee", "listing fee", "commission", "store plan"],
    "other": ["other", "miscellaneous", "office", "bank charge"],
}
SCUES = {
    "shipped": ["shipped", "delivered", "fulfilled", "completed"],
    "refunded": ["refunded", "returned", "money back"],
    "cancelled": ["cancelled", "canceled", "voided"],
}
VENDORS = {
    "inventory": ["Lark Wholesale", "Cobalt Supply Co", "Marlow Distributors", "Pinecrest Trading"],
    "shipping": ["ParcelPath", "Swift Haul", "Northline Carriers", "BoxCrate Depot"],
    "advertising": ["Brightfeed Media", "Clickbarn", "Orbit Social", "Pixel Harbor"],
    "software": ["Ledgerly", "Tallybook", "SheetWorks", "Cartwise"],
    "platform_fees": ["Shopmark", "Bazaarly", "Craftlane Market", "Stallhub"],
    "other": ["Corner Stationers", "First Civic Bank", "Paperline", "Dunmore Bank"],
}
LAB_ID = ["Order", "Order no", "Ref", "Order ID"]
LAB_QTY = ["Qty", "Quantity", "Units", "Pcs"]
LAB_PRICE = ["Unit price", "Price each", "List price"]
LAB_DISC = ["Disc", "Discount", "Promo off"]
LAB_STATUS = ["Status", "State", "Fulfilment"]
LAB_AMT = ["Amount", "Total", "Charge"]
LAB_CAT = ["Category", "Type", "Memo"]
ASKS = [
    "Here is my online store's order export and expense register for the month. Calculate gross sales, refunds, net revenue, total expenses by category and net profit.",
    "Please close the books for {month}: line totals per order, gross sales, refunds, net revenue, expenses by category including the processor fee, total expenses and net profit.",
    "Can you work out sales, refunds, expenses and profit for the month from the data below? Give me one JSON object.",
    "Month-end spreadsheet check for {store}: compute each order's line total, gross sales, refunds, net revenue, each expense category, total expenses and net profit.",
]


class R:
    def __init__(self, seed, n):
        self.s = seed
        self.n = n
        self.k = 0

    def u(self):
        self.k += 1
        return int(hashlib.sha256(f"{self.s}-{self.n}-{self.k}".encode()).hexdigest()[:15], 16)

    def ri(self, a, b):
        return a + self.u() % (b - a + 1)

    def ch(self, lst):
        return lst[self.u() % len(lst)]

    def shuffle(self, lst):
        keyed = [(self.u(), i, x) for i, x in enumerate(lst)]
        keyed.sort()
        return [x for _, _, x in keyed]


def money(x, comma, dollar):
    s = f"{x:,.2f}" if comma else f"{x:.2f}"
    return ("$" if dollar else "") + s


def pct(v, style):
    s = str(int(v)) if float(v).is_integer() else str(v)
    return s + "%" if style == 0 else s + " percent"


def build(seed, n):
    r = R(seed, n)
    store, prefix = STORES[r.ri(0, len(STORES) - 1)]
    mi = r.ri(0, 11)
    month = MONTHS[mi]
    year = r.ri(2023, 2025)
    comma = r.ri(0, 1)
    dollar = r.ri(0, 1)
    pstyle = r.ri(0, 1)
    cnt = r.ri(2, 9)
    if r.ri(0, 14) == 0:
        cnt = 1
    num = r.ri(100, 29000)
    orders, extras = [], []
    for i in range(cnt):
        num += r.ri(1, 4)
        x = r.ri(0, 9)
        status = "shipped" if x < 6 else ("refunded" if x < 8 else "cancelled")
        qty = r.ri(20, 150) if r.ri(0, 9) == 0 else r.ri(1, 12)
        if r.ri(0, 9) == 0:
            cents = r.ri(15000, 180000)
        else:
            cents = r.ri(250, 9500)
        if r.ri(0, 3) == 0:
            cents = max(100, cents // 100 * 100)
        d = r.ch([0, 0, 0, 5, 10, 10, 15, 20, 2.5, 12.5, 7.5, 25])
        orders.append({"order_id": f"{prefix}-{num}", "quantity": qty, "unit_price": round(cents / 100, 2),
                       "discount_percent": d, "status": status})
        extras.append({"cust": r.ch(FIRST) + " " + r.ch(LAST), "city": r.ch(CITIES),
                       "sku": f"{r.ch(SKUP)}-{r.ri(100, 999)}", "dd": r.ri(1, 28),
                       "scue": r.ch(SCUES[status])})
    fee = r.ch([2.9, 3, 2.5, 3.5, 2.7, 2.2, 1.9, 4])
    ecnt = r.ri(3, 8)
    base = r.ri(0, 5)
    rot = r.ri(0, 2) != 0
    expenses, eext = [], []
    for i in range(ecnt):
        cat = CATS[(base + i) % 6] if (rot and i < 6) else r.ch(CATS)
        rng = {"inventory": (20000, 600000), "shipping": (800, 60000), "advertising": (2000, 150000),
               "software": (900, 15000), "platform_fees": (500, 30000), "other": (300, 20000)}[cat]
        c = r.ri(*rng)
        if cat == "inventory" and r.ri(0, 5) == 0:
            c = r.ri(800000, 2500000)
        expenses.append({"category": cat, "amount": round(c / 100, 2)})
        eext.append({"cue": r.ch(CUES[cat]), "vendor": r.ch(VENDORS[cat]), "dd": r.ri(1, 28),
                     "ref": r.ri(1000, 9999)})
    facts = {"orders": orders, "processing_fee_percent": fee, "expenses": expenses}
    layout = (n + seed) % 3
    ask = r.ch(ASKS).format(store=store, month=month)
    ask_first = r.ri(0, 1)
    feelines = [
        f"Payment processor fee: {pct(fee, pstyle)} of gross sales (it is not in the expense register).",
        f"The processor rate on gross sales is {pct(fee, pstyle)}.",
        f"Our card processor takes {pct(fee, pstyle)} of gross sales before payout.",
    ]
    feeline = r.ch(feelines)
    lab = {"id": r.ch(LAB_ID), "qty": r.ch(LAB_QTY), "price": r.ch(LAB_PRICE), "disc": r.ch(LAB_DISC),
           "status": r.ch(LAB_STATUS), "date": "Date", "cust": "Customer", "sku": "SKU"}
    elab = {"amt": r.ch(LAB_AMT), "cat": r.ch(LAB_CAT), "date": "Date", "vendor": "Vendor", "ref": "Ref"}

    def dstr(dd):
        return f"{year}-{mi + 1:02d}-{dd:02d}"

    def mdd(dd):
        return f"{month} {dd}"

    if layout == 0:
        delim = r.ch([" | ", "\t", " ; "])
        opt = r.shuffle(["date", "cust", "sku"])[r.ri(0, 2):]
        cols = r.shuffle(["id", "qty", "price", "disc", "status"] + opt)

        def cell(o, e, c):
            return {"id": o["order_id"], "date": dstr(e["dd"]), "cust": e["cust"], "sku": e["sku"],
                    "qty": str(o["quantity"]), "price": money(o["unit_price"], comma, dollar),
                    "disc": pct(o["discount_percent"], pstyle), "status": e["scue"]}[c]
        lines = [f"{store} - order export, {month} {year}", delim.join(lab[c] for c in cols)]
        for o, e in zip(orders, extras):
            lines.append(delim.join(cell(o, e, c) for c in cols))
        lines.append("")
        lines.append("Expense register")
        ecols = ["date", "vendor", "cat", "amt", "ref"]
        if r.ri(0, 1):
            ecols.remove(r.ch(["date", "vendor", "ref"]))
        ecols = r.shuffle(ecols)
        lines.append(delim.join(elab[c] for c in ecols))
        for x, e in zip(expenses, eext):
            vals = {"date": dstr(e["dd"]), "vendor": e["vendor"], "cat": e["cue"],
                    "amt": money(x["amount"], comma, dollar), "ref": str(e["ref"])}
            lines.append(delim.join(vals[c] for c in ecols))
        lines.append("")
        lines.append(feeline)
        body = "\n".join(lines)
        text = ask + "\n\n" + body if ask_first else body + "\n\n" + ask
    elif layout == 1:
        sents = []
        for i, (o, e) in enumerate(zip(orders, extras)):
            price = money(o["unit_price"], comma, dollar)
            disc = pct(o["discount_percent"], pstyle)
            t = r.ri(1, 3)
            if i == 0 and not ask_first:
                t = 2
            if t == 1:
                s = (f"{e['cust']} ordered {o['quantity']} x {e['sku']} as {o['order_id']} at {price} each "
                     f"with {disc} off, and the order is marked {e['scue']}.")
            elif t == 2:
                s = (f"{o['order_id']} ({mdd(e['dd'])}) was placed by {e['cust']} in {e['city']} for "
                     f"{o['quantity']} units of {e['sku']} priced at {price} each, discount {disc}, "
                     f"status {e['scue']}.")
            else:
                s = (f"On {mdd(e['dd'])}, {e['cust']} from {e['city']} bought {o['quantity']} pcs of "
                     f"{e['sku']} under order {o['order_id']} at {price} per unit with a {disc} discount; "
                     f"it shows as {e['scue']}.")
            sents.append(s)
        esents = []
        for x, e in zip(expenses, eext):
            amt = money(x["amount"], comma, dollar)
            t = r.ri(1, 3)
            if t == 1:
                s = f"{e['vendor']} billed {amt} on {mdd(e['dd'])} for {e['cue']}."
            elif t == 2:
                s = f"We paid {amt} for {e['cue']} to {e['vendor']} (ref {e['ref']})."
            else:
                s = f"Another {amt} went to {e['vendor']}, booked as {e['cue']}."
            esents.append(s)
        orders_p = f"{store} orders for {month} {year}: " if ask_first else ""
        para1 = orders_p + " ".join(sents)
        para2 = "Spending this month. " + " ".join(esents) + " " + feeline
        body = para1 + "\n\n" + para2
        text = ask + "\n\n" + body if ask_first else body + "\n\n" + ask
    else:
        order_parts = ["id", "date", "cust", "qty", "price", "disc", "status"]
        rest = r.shuffle(order_parts[1:])
        order_parts = ["id"] + rest if r.ri(0, 2) else r.shuffle(order_parts)
        olines = []
        for o, e in zip(orders, extras):
            vals = {"id": o["order_id"], "date": dstr(e["dd"]), "cust": e["cust"],
                    "qty": f"{lab['qty'].lower()} {o['quantity']}",
                    "price": f"{lab['price'].lower()} {money(o['unit_price'], comma, dollar)}",
                    "disc": f"{lab['disc'].lower()} {pct(o['discount_percent'], pstyle)}",
                    "status": e["scue"]}
            olines.append(" ; ".join(vals[c] for c in order_parts))
        slines = []
        j = r.ri(0, 1)
        for x, e in zip(expenses, eext):
            amt = money(x["amount"], comma, dollar)
            if j:
                slines.append(f"{dstr(e['dd'])}  {e['vendor']}  {e['cue']}  {amt}  ref {e['ref']}")
            else:
                slines.append(f"{e['vendor']} on {dstr(e['dd'])}: {e['cue']}, charged {amt} (ref {e['ref']})")
        slug = store.lower().replace(" ", "")
        mail = (f"=== Document 1: message from the owner ===\nFrom: owner@{slug}.example\n"
                f"Subject: {month} close\n\n{ask} {feeline}")
        orderdoc = f"=== Document 2: order export, {month} {year} ===\n" + "\n".join(olines)
        stmt = "=== Document 3: card and bank statement lines ===\n" + "\n".join(slines)
        text = "\n\n".join([mail, orderdoc, stmt] if ask_first else [orderdoc, stmt, mail])
    return facts, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        facts, text = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t151-{n:02d}", "sample_no": 151, "input": text, "facts": facts}
        print(json.dumps(row))


main()
