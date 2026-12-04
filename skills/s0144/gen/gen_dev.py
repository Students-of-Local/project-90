import argparse
import hashlib
import json

STORES = [
    ("Harbor Supply Co", "HS", "harborsupply", "orders"),
    ("Juniper Pet Goods", "JP", "juniperpet", "shop"),
    ("Tidewater Tools LLC", "TT", "tidewatertools", "sales"),
    ("Brightleaf Teas", "BL", "brightleaf", "hello"),
    ("Northgate Cycle Parts", "NG", "northgatecycle", "orders"),
    ("Quill and Ember Stationery", "QE", "quillember", "service"),
    ("Copperfield Kitchenware Inc", "CK", "copperfield", "orders"),
    ("Mossy Oak Candle Works", "MO", "mossyoak", "cart"),
    ("Pinecrest Outfitters", "PC", "pinecrest", "help"),
    ("Lantern Row Books", "LR", "lanternrow", "store"),
    ("Saltmarsh Surf Shop", "SM", "saltmarsh", "orders"),
    ("Verdant Seed Company", "VS", "verdantseed", "shop"),
]

FIRST = ["Dana", "Priya", "Tom", "Mei-Lin", "Luis", "Alice", "Marcus", "Elena", "Owen", "Fatima",
         "Gabriel", "Hannah", "Ibrahim", "Joanna", "Kenji", "Lena", "Mateo", "Nadia", "Oscar", "Paula",
         "Quentin", "Rosa", "Sven", "Tara", "Umar", "Vera", "Wesley", "Ximena", "Yusuf", "Zoe",
         "Anna-Marie", "Bruno"]
LAST = ["Whitfield", "Nair", "Reyes", "O'Connor", "Ferreira", "Brandt", "Okafor", "Lindqvist", "Haddad",
        "Kowalski", "Mendez", "Nakamura", "Petrov", "Quinn", "Rasmussen", "Sandoval", "Thackeray", "Underhill",
        "Vasquez", "Wójcik", "Xu", "Yamamoto", "Zielinski", "O'Dell", "Abernathy", "Castellano", "Dubois",
        "Esposito", "Fitzgerald", "Gallagher", "Hartmann", "Ivanova"]
DOMAINS = ["mailbox.example", "inbox.example", "post.example", "webmail.example", "letterbox.example"]

ITEMS = [
    ("Cedar planter box", 20, 60), ("Garden kneeler", 12, 30), ("Brass hose nozzle", 8, 25),
    ("Terracotta pot", 5, 18), ("Rain gauge", 4, 15), ("Orthopedic dog bed XL", 300, 1300),
    ("Salmon treats 12 oz", 5, 12), ("Clip-on bird feeder", 7, 20), ("Standing desk frame", 280, 1450),
    ("Espresso machine", 380, 1900), ("Loose leaf sencha tin", 9, 24), ("Bicycle chain lube", 6, 14),
    ("Carbon fork set", 150, 1100), ("Fountain pen kit", 25, 140), ("Dotted notebook", 6, 16),
    ("Cast iron skillet", 30, 90), ("Silicone spatula set", 8, 22), ("Soy candle lavender", 10, 28),
    ("Wool hiking socks", 12, 26), ("Trail headlamp", 22, 65), ("Paperback mystery novel", 7, 19),
    ("Surf wax bar", 2, 6), ("Rash guard", 28, 58), ("Heirloom tomato seeds", 3, 9),
    ("Raised garden bed kit", 90, 260), ("Chef knife 8 inch", 45, 180), ("Stainless water bottle", 14, 36),
    ("Torque wrench", 55, 240), ("Cordless drill combo", 120, 520), ("Cat scratching tower", 40, 150),
]

SCEN = [
    ("paid", "shipped", 1, 1), ("paid", "shipped", 1, 1), ("paid", "packing", 0, 0),
    ("paid", "packing", 1, 0), ("auth_only", "packing", 0, 0), ("auth_only", "backorder", 0, 0),
    ("paid", "backorder", 0, 0), ("declined", "packing", 0, 0), ("declined", "cancelled", 0, 0),
    ("refunded", "cancelled", 0, 0), ("refunded", "shipped", 1, 1), ("paid", "cancelled", 0, 0),
    ("auth_only", "shipped", 1, 1), ("paid", "shipped", 1, 1),
]

PAY_CUES = {"paid": ["PAID", "Captured"], "auth_only": ["AUTH ONLY", "Authorized"],
            "declined": ["DECLINED", "Card failed"], "refunded": ["REFUNDED", "Refund issued"]}
SHIP_CUES = {"shipped": ["SHIPPED", "Dispatched"], "packing": ["PACKING", "Picking"],
             "backorder": ["BACKORDER", "Awaiting stock"], "cancelled": ["CANCELLED", "Order voided"]}
CAR_CUES = {"ups": ["UPS"], "fedex": ["FedEx"], "usps": ["USPS"], "dhl": ["DHL"],
            "none": ["no carrier", "carrier TBD"]}
OLOG = {"done": ["order e-mail DONE", "order conf DONE"], "open": ["order e-mail OPEN", "order conf OPEN"]}
SLOG = {"done": ["ship e-mail DONE", "ship conf DONE"], "open": ["ship e-mail OPEN", "ship conf OPEN"]}

LEADS = [
    "Please deliver the e-mail confirmations for completed transactions and shipments from this export; I need to know who gets what today.",
    "Task for the afternoon: work out which order confirmation and shipping confirmation e-mails get delivered now and which do not.",
    "Going through today's orders to deliver confirmation e-mails to customers - here is the export.",
    "Can you build the confirmation e-mail delivery queue (order and shipment e-mails) from the data below?",
    "Before the 4 pm mail run I have to deliver the transaction and shipment confirmations, so here is what the system has.",
]


class R:
    def __init__(self, seed, n):
        self.base = f"{seed}-{n}"
        self.c = 0

    def nxt(self):
        self.c += 1
        return int(hashlib.sha256(f"{self.base}-{self.c}".encode()).hexdigest(), 16)

    def below(self, k):
        return self.nxt() % k

    def pick(self, seq):
        return seq[self.below(len(seq))]

    def chance(self, pct):
        return self.below(100) < pct


def shuffle(r, lst):
    lst = list(lst)
    for i in range(len(lst) - 1, 0, -1):
        j = r.below(i + 1)
        lst[i], lst[j] = lst[j], lst[i]
    return lst


def digits(r, k):
    return "".join(str(r.below(10)) for _ in range(k))


def gen_tracking(r, carrier):
    if carrier == "ups":
        al = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789"
        return "1Z" + "".join(r.pick(al) for _ in range(6)) + digits(r, 10)
    if carrier == "fedex":
        return digits(r, 12 if r.chance(70) else 15)
    if carrier == "usps":
        return "9400" + digits(r, 18)
    return digits(r, 10)


def money(x, commas, dollar):
    s = f"{x:,.2f}" if commas else f"{x:.2f}"
    return "$" + s if dollar else s


def mk_order(r, prefix, num, used, scen):
    pay, ship, car_assigned, track_real = scen
    while True:
        first = r.pick(FIRST)
        last = r.pick(LAST)
        name = f"{first} {last}"
        if name not in used:
            used.add(name)
            break
    f = first.lower().replace("-", "")
    l = "".join(c for c in last.lower() if c.isascii() and c.isalnum())
    st = r.below(4)
    local = [f"{f}.{l}", f"{f[0]}{l}", f"{f}_{l}", f"{f}{l}{10 + r.below(89)}"][st]
    email = f"{local}@{r.pick(DOMAINS)}"
    carrier = r.pick(["ups", "fedex", "usps", "dhl"]) if car_assigned else "none"
    tracking = gen_tracking(r, carrier) if track_real else "PENDING"
    if pay == "paid":
        olog = "done" if r.chance(55) else "open"
    elif pay == "refunded":
        olog = "done" if r.chance(70) else "open"
    else:
        olog = "done" if r.chance(12) else "open"
    if ship == "shipped":
        slog = "done" if r.chance(45) else "open"
    else:
        slog = "done" if r.chance(8) else "open"
    nlines = 1 + r.below(3)
    lines = []
    names = set()
    while len(lines) < nlines:
        nm, lo, hi = r.pick(ITEMS)
        if nm in names:
            continue
        names.add(nm)
        price = lo + r.below(hi - lo + 1) + r.pick([0, 0.25, 0.5, 0.75, 0.95, 0.99])
        price = round(price, 2)
        q = 12 if r.chance(5) else 1 + r.below(5)
        lines.append({"item": nm, "quantity": q, "unit_price": price})
    fee = r.pick([0.0, 4.99, 5.5, 6.0, 7.95, 8.0, 9.95, 12.5, 14.25])
    fact = {
        "order_id": f"{prefix}-{num}",
        "customer_name": name,
        "customer_email": email,
        "payment_status": pay,
        "shipment_status": ship,
        "carrier": carrier,
        "tracking_number": tracking,
        "order_email_log": olog,
        "ship_email_log": slog,
        "shipping_fee": fee,
        "lines": lines,
    }
    extra = {
        "placed": f"{1 + r.below(12):02d}-{1 + r.below(28):02d} {r.below(24):02d}:{r.below(60):02d}",
        "city": r.pick(["Dayton", "Tacoma", "Reno", "Omaha", "Albany", "Boise", "Tulsa", "Raleigh", "Duluth"]),
        "chan": r.pick(["web", "app", "marketplace", "phone"]),
        "sku": f"SK-{1000 + r.below(8999)}",
        "bin": f"{r.pick('ABCDEF')}{1 + r.below(40)}",
        "card": digits(r, 4),
    }
    return fact, extra


def layout_table(r, ctx):
    orders, extras = ctx["orders"], ctx["extras"]
    store, frm, date, cm, dl = ctx["store"], ctx["frm"], ctx["date"], ctx["commas"], ctx["dollar"]
    cue = ctx["cue"]
    lab = {
        "id": r.pick(["Order", "Order #", "Ref", "Order no"]),
        "cust": r.pick(["Customer", "Name", "Bill-to"]),
        "email": r.pick(["E-mail", "Email", "Contact address"]),
        "pay": r.pick(["Payment", "Pay status", "Gateway"]),
        "ship": r.pick(["Fulfillment", "Ship status", "Pick/pack"]),
        "carrier": r.pick(["Carrier", "Service", "Ship via"]),
        "tracking": r.pick(["Tracking", "Tracking no", "Trk #"]),
        "fee": r.pick(["Ship fee", "S&H", "Shipping", "Postage"]),
        "mail": r.pick(["Mail log", "E-mail log", "Notifications"]),
        "mailo": r.pick(["Order mail", "Conf mail 1", "Txn e-mail"]),
        "mails": r.pick(["Ship mail", "Conf mail 2", "Dispatch e-mail"]),
        "placed": "Placed", "city": "Ship-to", "chan": "Channel",
    }
    keys = shuffle(r, ["cust", "email", "pay", "ship", "carrier", "tracking", "fee"])
    if r.chance(50):
        keys.append("mail")
    else:
        keys += ["mailo", "mails"]
    keys = shuffle(r, keys)
    for ex in shuffle(r, ["placed", "city", "chan"])[:1 + r.below(2)]:
        keys.insert(r.below(len(keys) + 1), ex)
    keys = ["id"] + keys

    def cell(k, o, e):
        if k == "id":
            return o["order_id"]
        if k == "cust":
            return o["customer_name"]
        if k == "email":
            return o["customer_email"]
        if k == "pay":
            return PAY_CUES[o["payment_status"]][cue["pay"]]
        if k == "ship":
            return SHIP_CUES[o["shipment_status"]][cue["ship"]]
        if k == "carrier":
            return CAR_CUES[o["carrier"]][cue["car"] if o["carrier"] == "none" else 0]
        if k == "tracking":
            return o["tracking_number"]
        if k == "fee":
            return money(o["shipping_fee"], cm, dl)
        if k == "mail":
            return OLOG[o["order_email_log"]][cue["log"]] + " / " + SLOG[o["ship_email_log"]][cue["log"]]
        if k == "mailo":
            return OLOG[o["order_email_log"]][cue["log"]]
        if k == "mails":
            return SLOG[o["ship_email_log"]][cue["log"]]
        return e[k]

    name_first = r.chance(50)
    lead = r.pick(LEADS)
    if name_first:
        head = f"{store} order export {date}"
    else:
        head = f"Order export {date} for the shop {store} pulled before the afternoon run"
    sender = r.pick([
        "Sender address for customer e-mails {f} - replies go to support",
        "From address {f} is used for every message that leaves the shop",
    ]).format(f=frm)
    out = [head, lead, sender] if name_first else [lead, head, sender]
    out.append("")
    out.append("| " + " | ".join(lab[k] for k in keys) + " |")
    for o, e in zip(orders, extras):
        out.append("| " + " | ".join(cell(k, o, e) for k in keys) + " |")
    out.append("")
    ql = r.pick(["Qty", "Quantity", "Units"])
    pl = r.pick(["Unit price", "Price ea", "Each"])
    il = r.pick(["Item", "Description", "Product"])
    out.append(f"| {lab['id']} | SKU | {il} | {ql} | {pl} |")
    for o, e in zip(orders, extras):
        for ln in o["lines"]:
            out.append(f"| {o['order_id']} | {e['sku']} | {ln['item']} | {ln['quantity']} | {money(ln['unit_price'], cm, dl)} |")
    out.append("")
    out.append(r.pick([
        "Held orders should stay out of the next mail batch until someone checks them.",
        "Marketplace orders are handled by the same mail run as web orders.",
    ]))
    return "\n".join(out)


def layout_prose(r, ctx):
    orders, extras = ctx["orders"], ctx["extras"]
    store, frm, date, cm, dl = ctx["store"], ctx["frm"], ctx["date"], ctx["commas"], ctx["dollar"]
    cue = ctx["cue"]
    istyle = r.below(3)
    feestyle = r.below(3)
    name_first = r.chance(50)
    lead = r.pick(LEADS)
    if name_first:
        intro = f"{store} sends its customer e-mails from {frm} and this is the order export for {date}. {lead}"
    else:
        intro = f"{lead} The shop is {store} and its e-mails leave from the sender address {frm} for the export dated {date}."
    paras = [intro, ""]
    for o in orders:
        t = r.below(3)
        nm, em, oid = o["customer_name"], o["customer_email"], o["order_id"]
        s1 = [
            f"Order {oid} came from {nm} who gave the address {em} at checkout.",
            f"{nm} placed order {oid} and the receipt should go to {em} as usual.",
            f"For {nm} reachable at {em} the order number is {oid} in our system.",
        ][t]
        payc = PAY_CUES[o["payment_status"]][cue["pay"]]
        s2 = r.pick([
            f"The payment gateway shows {payc} for it.",
            f"Payment state: {payc} according to the processor.",
        ])
        shipc = SHIP_CUES[o["shipment_status"]][cue["ship"]]
        if o["carrier"] == "none":
            cp = "has " + CAR_CUES["none"][cue["car"]] + " so far"
        else:
            cp = r.pick(["goes by ", "is with "]) + CAR_CUES[o["carrier"]][0] + " as the carrier"
        s3 = f"Fulfillment shows {shipc} and the parcel {cp} with tracking number {o['tracking_number']} on the label."
        s4 = f"The mail log lists {OLOG[o['order_email_log']][cue['log']]} and {SLOG[o['ship_email_log']][cue['log']]} right now."
        parts = []
        for ln in o["lines"]:
            p = money(ln["unit_price"], cm, dl)
            q = ln["quantity"]
            if istyle == 0:
                parts.append(f"{q} x {ln['item']} at {p} each")
            elif istyle == 1:
                parts.append(f"{ln['item']} qty {q} at {p} per unit")
            else:
                parts.append(f"{q} units of {ln['item']} priced {p} apiece")
        cart = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
        fee = money(o["shipping_fee"], cm, dl)
        fs = [f"a shipping fee of {fee} was charged", f"postage of {fee} was added", f"S&H came to {fee} on the order"][feestyle]
        s5 = f"The cart holds {cart} and {fs}."
        seq = [s1, s2, s3, s4, s5]
        paras.append(" ".join(seq))
        paras.append("")
    paras.append("Everything above is what the storefront has right now.")
    return "\n".join(paras)


def layout_packet(r, ctx):
    orders, extras = ctx["orders"], ctx["extras"]
    store, frm, date, cm, dl = ctx["store"], ctx["frm"], ctx["date"], ctx["commas"], ctx["dollar"]
    cue = ctx["cue"]
    idl = r.pick(["Order", "PO ref", "Order no"])
    ql = r.pick(["qty", "quantity", "units"])
    pl = r.pick(["unit price", "price each", "@"])
    fl = r.pick(["Shipping fee", "S&H", "Postage"])
    docs = []
    d1 = ["=== Storefront order sheet ==="]
    for o, e in zip(orders, extras):
        d1.append(f"{idl} {o['order_id']} | {o['customer_name']} | {o['customer_email']} | placed {e['placed']} via {e['chan']}")
        for ln in o["lines"]:
            d1.append(f"  - {ln['item']} | {ql} {ln['quantity']} | {pl} {money(ln['unit_price'], cm, dl)}")
        d1.append(f"  {fl} {money(o['shipping_fee'], cm, dl)} (added at checkout)")
    docs.append("\n".join(d1))
    d2 = ["=== Payment gateway report ==="]
    for o, e in zip(orders, extras):
        d2.append(f"{o['order_id']} | {PAY_CUES[o['payment_status']][cue['pay']]} | card ending {e['card']} | batch {r.below(900) + 100}")
    docs.append("\n".join(d2))
    d3 = ["=== Warehouse pick list and carrier manifest ==="]
    for o, e in zip(orders, extras):
        c = CAR_CUES[o["carrier"]][cue["car"] if o["carrier"] == "none" else 0]
        d3.append(f"{o['order_id']} | {SHIP_CUES[o['shipment_status']][cue['ship']]} | {c} | tracking {o['tracking_number']} | bin {e['bin']}")
    docs.append("\n".join(d3))
    d4 = ["=== E-mail log extract ==="]
    for o, e in zip(orders, extras):
        d4.append(f"{o['order_id']} | {OLOG[o['order_email_log']][cue['log']]} | {SLOG[o['ship_email_log']][cue['log']]} | last sync {r.below(24):02d}:{r.below(60):02d}")
    docs.append("\n".join(d4))
    docs = shuffle(r, docs)
    lead = r.pick(LEADS)
    if r.chance(50):
        memo = f"{store} customer care memo {date}\n{lead} Confirmations leave from {frm} and the four reports below are all I could pull."
    else:
        memo = f"MEMO {date}\n{lead} This is for {store}; confirmations leave from {frm} and the four reports below are all I could pull."
    return memo + "\n\n" + "\n\n".join(docs)


def make_row(seed, n):
    r = R(seed, n)
    store, prefix, dom, local = STORES[(seed * 4 + n * 3 + r.below(2)) % len(STORES)]
    frm = f"{local}@{dom}.example"
    date = f"2025-{1 + r.below(12):02d}-{1 + r.below(28):02d}"
    count = 3 + r.below(4)
    num = 10000 + r.below(80000)
    base = r.below(len(SCEN)) + seed * 5 + n * 7
    used = set()
    orders, extras = [], []
    for i in range(count):
        scen = SCEN[(base + i * 3) % len(SCEN)]
        o, e = mk_order(r, prefix, num, used, scen)
        orders.append(o)
        extras.append(e)
        num += 1 + r.below(3)
    ctx = {
        "orders": orders, "extras": extras, "store": store, "frm": frm, "date": date,
        "commas": r.chance(50), "dollar": r.chance(50),
        "cue": {"pay": r.below(2), "ship": r.below(2), "car": r.below(2), "log": r.below(2)},
    }
    lay = (n + seed) % 3
    if lay == 0:
        text = layout_table(r, ctx)
    elif lay == 1:
        text = layout_prose(r, ctx)
    else:
        text = layout_packet(r, ctx)
    facts = {"store_name": store, "from_address": frm, "orders": orders}
    return {"id": f"d-s{seed}-t144-{n:02d}", "sample_no": 144, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(make_row(a.seed, n)))


if __name__ == "__main__":
    main()
