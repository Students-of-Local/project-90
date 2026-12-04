import argparse
import hashlib
import json


SAMPLE_NO = 144

STORES = [
    ("Bramble Twine Co", "orders@brambletwine.example", "BT"),
    ("Lumen Glassworks", "ship@lumenglass.example", "LG"),
    ("Kestrel Outdoor Co", "desk@kestreloutdoor.example", "KO"),
    ("Marlowe Paper Goods", "mail@marlowepaper.example", "MP"),
    ("Quill Canvas Co", "sales@quillcanvas.example", "QC"),
    ("Northline Pet Supply", "shop@northlinepet.example", "NP"),
    ("Redoak Tool Room", "hello@redoaktools.example", "RT"),
    ("Fable Yarn Studio", "loop@fableyarn.example", "FY"),
    ("Copperlane Home Co", "notify@copperlane.example", "CL"),
    ("Wicker Lane Market", "outbox@wickerlane.example", "WL"),
]

CATALOGS = {
    "BT": ["Jute shopper tote", "Twine dispensary", "Cedar planter box", "Garden kneeler", "Brass hose nozzle", "Terracotta saucer", "Rain gauge", "Canvas kneeler pad"],
    "LG": ["Seeded tumbler", "Amber bud vase", "Clear cake stand", "Ripple carafe", "Frosted sconce", "Glass straw set", "Pebble paperweight", "Dome cloche"],
    "KO": ["Wool camp blanket", "Tin storm lantern", "Maple walking stick", "Enamel camp cup", "Waxed match sleeve", "Trail bandana", "Cedar fire starter", "Trail towel"],
    "MP": ["Cotton rag paper", "Bone folder", "Linen envelope pack", "Ink sample card", "Deckled card set", "Kraft mailer", "Ribbon spool", "Blotter sheet"],
    "QC": ["Graphite pencil tin", "Stretched canvas", "Hog bristle brush", "Kneaded eraser", "Willow charcoal", "Palette knife", "Cotton duck roll", "Masking tape pad"],
    "NP": ["Salmon biscuit tin", "Hemp leash", "Ceramic pet bowl", "Wool pet mat", "Feather teaser", "Travel water bottle", "Grooming rake", "Quiet chew ring"],
    "RT": ["Beech mallet", "Brass caliper", "Leather tool roll", "Marking awl", "Sharpening stone", "Try square", "Coping saw", "Beeswax block"],
    "FY": ["Merino skein", "Birch needles", "Stitch marker set", "Project tote", "Wool wash bar", "Pattern booklet", "Row counter", "Blocking mat"],
    "CL": ["Linen table runner", "Stoneware mug", "Oak cutting board", "Enamel colander", "Cast iron trivet", "Cotton apron", "Beeswax candle pair", "Ceramic pour over"],
    "WL": ["Honey jar", "Oat biscuit tin", "Wildflower soap", "Apple butter crock", "Herb drying rack", "Market basket", "Jam spoon", "Cloth produce bag"],
}

NAMES = [
    "Helen Cho", "Marcus Adeyemi", "Ruth Calder", "Owen Blake", "Elena Voss",
    "Jonah Keller", "Nora Feldman", "Isaac Okonkwo", "Mara Ellison", "Theo Brandt",
    "June Harlow", "Felix Moreau", "Ada Sorensen", "Wesley Park", "Lila Brennan",
    "Hugo Tanaka", "Camille Ortiz", "Andrej Petrov", "Greta Holm", "Simon Pell",
]

CITIES = ["Bend", "Provo", "Duluth", "Tulsa", "Reno", "Boise", "Erie", "Ogden", "Butte", "Laramie"]

NOTES = [
    "The buyer asked for a porch drop.",
    "A second photo of the shelf was requested.",
    "Gift ribbon was left off the carton.",
    "The bench flagged a scuffed corner.",
    "The slip was reprinted after a smudge.",
    "A spare carton was pulled from the loft.",
]

UNIT_CENTS = [450, 625, 799, 995, 1250, 1495, 1800, 2200, 2495, 3200, 3750, 4200, 5600, 6499, 8995, 12500, 14999, 18950, 24900]
SHIP_CENTS = [399, 499, 550, 650, 795, 899, 995, 1250, 1499, 1895]
LARGE_CENTS = [124999, 250000, 100050, 309900, 199995, 150025, 275050, 101099, 333300, 189975]

PAY_CUES = {
    "paid": ["PAID", "Captured"],
    "auth_only": ["AUTH ONLY", "Authorized"],
    "declined": ["DECLINED", "Card failed"],
    "refunded": ["REFUNDED", "Refund issued"],
}
FULFILL_CUES = {
    "shipped": ["SHIPPED", "Dispatched"],
    "packing": ["PACKING", "Picking"],
    "backorder": ["BACKORDER", "Awaiting stock"],
    "cancelled": ["CANCELLED", "Order voided"],
}
CARRIER_CUES = {
    "ups": ["UPS"],
    "fedex": ["FedEx"],
    "usps": ["USPS"],
    "dhl": ["DHL"],
    "none": ["no carrier", "carrier TBD"],
}
ORDER_MAIL_CUES = {
    "done": ["order e-mail DONE", "order conf DONE"],
    "open": ["order e-mail OPEN", "order conf OPEN"],
}
SHIP_MAIL_CUES = {
    "done": ["ship e-mail DONE", "ship conf DONE"],
    "open": ["ship e-mail OPEN", "ship conf OPEN"],
}
CARRIERS = ["ups", "fedex", "usps", "dhl"]
HOLDS = [
    ("auth_only", "packing"),
    ("declined", "cancelled"),
    ("refunded", "cancelled"),
    ("paid", "cancelled"),
    ("auth_only", "backorder"),
    ("declined", "packing"),
    ("refunded", "backorder"),
    ("declined", "backorder"),
    ("refunded", "packing"),
    ("auth_only", "cancelled"),
]
PLANS = [
    ["both_due", "ship_due", "order_due", "hold"],
    ["both_due", "ship_due", "hold"],
    ["both_due", "order_due", "ship_due", "already", "hold"],
    ["ship_due", "both_due", "order_due", "hold"],
    ["both_due", "already", "ship_due"],
    ["order_due", "both_due", "ship_due", "hold"],
    ["both_due", "hold", "ship_due", "order_due", "already"],
    ["ship_due", "order_due", "both_due"],
    ["both_due", "ship_due", "already", "hold"],
    ["hold", "both_due", "order_due", "ship_due"],
]
DOMAINS = ["mailbox.example", "inbox.example", "postbox.example", "letterbox.example", "parcels.example"]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def pick(seed, n, mod):
    return int.from_bytes(digest(seed, n)[:8], "big") % mod


def folio_tag(seed, row):
    raw = digest(seed, f"folio-{row}")
    alphabet = "abcdefghjkmnpqrstuvwxyz"
    return "".join(alphabet[b % len(alphabet)] for b in raw[:6])


def show_money(cents, fancy):
    whole, frac = divmod(int(cents), 100)
    plain = f"{whole}.{frac:02d}"
    number = json.loads(plain)
    shown = f"{whole:,}.{frac:02d}" if fancy and whole >= 1000 else plain
    if fancy:
        shown = "$" + shown
    return number, shown


def digits_from(seed, n, length):
    raw = digest(seed, n)
    out = []
    i = 0
    while len(out) < length:
        out.append(str(raw[i % len(raw)] % 10))
        i += 1
    if out[0] == "0":
        out[0] = "1"
    return "".join(out)


def cue(table, value, alt):
    options = table[value]
    return options[alt % len(options)]


def line_count(kind, row):
    if kind == "both_due":
        return 3 if row % 3 == 0 else 2
    if kind == "order_due" and row % 2 == 0:
        return 2
    return 1


def goods_clause(order, style):
    patterns = [
        "{item} listed, count {quantity} units, apiece {price}",
        "{item} on the pick ticket, count {quantity} units, ticket {price}",
        "{item} from the shelf card, count {quantity} units, marked {price}",
        "{item} in the bin, count {quantity} units, sticker {price}",
        "{item} pulled for the sale, count {quantity} units, rung {price}",
        "{item} described on the line, count {quantity} units, each {price}",
        "{item} named on the order, count {quantity} units, rate {price}",
        "{item} shown to the picker, count {quantity} units, figure {price}",
        "{item} called on the sheet, count {quantity} units, column {price}",
        "{item} written longhand, count {quantity} units, apiece {price}",
    ]
    joins = [
        ", plus ",
        ", also ",
        ", then ",
        ", and ",
        ", next ",
        ", and also ",
        ", followed by ",
        ", together with ",
        ", along with ",
        ", beside ",
    ]
    trails = [
        ", and the parcel postage {ship} after the picker checked the carton on the dock slip",
        ", with carton freight {ship} written on the rate sticker the bench kept",
        ", plus outbound postage {ship} copied from the scale tape this morning",
        ", alongside freight charge {ship} the clerk copied onto the carton face",
        ", and haul postage {ship} taken from the scale print the dock saved",
        ", then postage {ship} noted beneath the lines once the carton was weighed",
        ", postage line {ship} sits with the weighed carton the closer recorded",
        ", postage column {ship} entered after the weighmaster signed the tape",
        ", ship-out postage {ship} printed under the lines by the scale",
        ", and postage {ship} jotted once the carton left the bench for the door",
    ]
    bits = [
        patterns[style].format(item=ln["item"], quantity=ln["quantity"], price=ln["price_shown"])
        for ln in order["lines"]
    ]
    return joins[style].join(bits) + trails[style].format(ship=order["ship_shown"])


def statuses(kind, row):
    if kind == "both_due":
        return "paid", "shipped", "open", "open"
    if kind == "ship_due":
        return "paid", "shipped", "done", "open"
    if kind == "order_due":
        return "paid", "packing" if row % 2 == 0 else "backorder", "open", "open"
    if kind == "already":
        return "paid", "shipped", "done", "done"
    pay, fulfill = HOLDS[row % len(HOLDS)]
    if row % 2 == 0:
        return pay, fulfill, "done", "open"
    return pay, fulfill, "open", "done"


def carrier_for(kind, row):
    if kind == "both_due":
        return CARRIERS[row % 4]
    if kind == "ship_due":
        return CARRIERS[(row + 2) % 4]
    if kind == "already":
        return CARRIERS[(row + 1) % 4]
    return "none"


def tracking_for(carrier, seed, row, slot):
    if carrier == "none":
        return "PENDING"
    length = {"ups": 16, "fedex": 12, "usps": 22, "dhl": 10}[carrier]
    body = digits_from(seed, f"trk-{row}-{slot}", length)
    if carrier == "ups":
        return "1Z" + body
    return body


def build_order(seed, row, slot, kind, store_prefix, catalog, name, fancy):
    pay, fulfill, order_log, ship_log = statuses(kind, row)
    carrier = carrier_for(kind, row)
    alt = 0 if (row + slot) % 5 == 0 else 1
    pool = list(catalog)
    lines = []
    for i in range(line_count(kind, row)):
        item = pool.pop(pick(seed, f"item-{row}-{slot}-{i}", len(pool)))
        if i == 0:
            qty = 1 + (row % 8)
        else:
            qty = 1 + pick(seed, f"qty-{row}-{slot}-{i}", 8)
        if kind == "both_due" and i == 0:
            cents = LARGE_CENTS[row % len(LARGE_CENTS)]
        else:
            cents = UNIT_CENTS[pick(seed, f"px-{row}-{slot}-{i}", len(UNIT_CENTS))]
        number, shown = show_money(cents, fancy)
        lines.append({"item": item, "quantity": qty, "unit_price": number, "price_shown": shown})
    ship_cents = 0 if kind == "ship_due" else SHIP_CENTS[pick(seed, f"ship-{row}-{slot}", len(SHIP_CENTS))]
    ship_number, ship_shown = show_money(ship_cents, fancy)
    first, last = name.lower().split()
    email = f"{first}.{last}@{DOMAINS[(row + slot) % len(DOMAINS)]}"
    number = 10000 + slot * 10000 + pick(seed, f"oid-{row}-{slot}", 10000)
    return {
        "order_id": f"{store_prefix}-{number}",
        "customer_name": name,
        "customer_email": email,
        "payment_status": pay,
        "shipment_status": fulfill,
        "carrier": carrier,
        "tracking_number": tracking_for(carrier, seed, row, slot),
        "order_email_log": order_log,
        "ship_email_log": ship_log,
        "shipping_fee": ship_number,
        "lines": lines,
        "pay_cue": cue(PAY_CUES, pay, alt),
        "fulfill_cue": cue(FULFILL_CUES, fulfill, alt),
        "carrier_cue": cue(CARRIER_CUES, carrier, alt),
        "order_mail": cue(ORDER_MAIL_CUES, order_log, alt),
        "ship_mail": cue(SHIP_MAIL_CUES, ship_log, alt),
        "ship_shown": ship_shown,
        "note": NOTES[pick(seed, f"note-{row}-{slot}", len(NOTES))],
    }


def public_order(order):
    return {
        "order_id": order["order_id"],
        "customer_name": order["customer_name"],
        "customer_email": order["customer_email"],
        "payment_status": order["payment_status"],
        "shipment_status": order["shipment_status"],
        "carrier": order["carrier"],
        "tracking_number": order["tracking_number"],
        "order_email_log": order["order_email_log"],
        "ship_email_log": order["ship_email_log"],
        "shipping_fee": order["shipping_fee"],
        "lines": [
            {"item": ln["item"], "quantity": ln["quantity"], "unit_price": ln["unit_price"]}
            for ln in order["lines"]
        ],
    }


def render_0(store, sender, orders, tag, city):
    parts = [
        f"NIGHT PACKET folio {tag}",
        f"Shop floor, {city} desk",
        store,
        f"Sending mailbox {sender}",
        "The night clerk sends two kinds of customer e-mail from this packet: a charge confirmation for each sale whose payment has cleared and whose order-mail flag is still open, and a dispatch confirmation for each parcel that has left while its ship-mail flag is still open.",
        "",
    ]
    for order in orders:
        parts.append(f"Buyer {order['customer_name']} reachable at {order['customer_email']} on sale {order['order_id']}.")
        parts.append(f"Gateway reads {order['pay_cue']}. Dock board reads {order['fulfill_cue']}. Haul {order['carrier_cue']}. Waybill {order['tracking_number']}.")
        parts.append(f"Mail room {order['order_mail']}. Mail room {order['ship_mail']}.")
        parts.append(goods_clause(order, 0) + ".")
        parts.append(order["note"])
        parts.append("")
    return "\n".join(parts)


def render_1(store, sender, orders, tag, city):
    parts = [
        f"THREE REGISTERS folio {tag}",
        f"Bookkeeper copy for the {city} seller desk",
        f"From mailbox {sender}",
        store,
        "Work the open mail flags only. Completed charges need an order confirmation e-mail. Parcels that have already gone out need a shipment confirmation e-mail.",
        "",
        "REGISTER A charge and goods",
    ]
    for order in orders:
        parts.append(f"Sale {order['order_id']} / buyer {order['customer_name']} / {order['customer_email']} / gateway {order['pay_cue']}")
        parts.append(goods_clause(order, 1) + ".")
    parts.append("")
    parts.append("REGISTER B dock")
    for order in orders:
        parts.append(f"Sale {order['order_id']} / dock {order['fulfill_cue']} / assignment {order['carrier_cue']} / waybill {order['tracking_number']}")
    parts.append("")
    parts.append("REGISTER C mail flags")
    for order in orders:
        parts.append(f"Sale {order['order_id']} / {order['order_mail']} / {order['ship_mail']}. {order['note']}")
    parts.append("")
    return "\n".join(parts)


def render_2(store, sender, orders, tag, city):
    parts = [
        f"Seller {store} wrote from {sender} about folio {tag} at the {city} bench.",
        "Please prepare the outbound customer messages tonight. One message confirms the completed transaction. A second message confirms shipment once the carton is on a truck. Skip flags already marked done, and skip charges that never cleared.",
        "",
    ]
    for order in orders:
        parts.append(" ".join([
            f"Regarding {order['customer_name']} ({order['customer_email']}), sale {order['order_id']} shows gateway {order['pay_cue']}, dock {order['fulfill_cue']}, haul {order['carrier_cue']}, waybill {order['tracking_number']}, {order['order_mail']}, and {order['ship_mail']}.",
            goods_clause(order, 2) + ".",
            order["note"],
        ]))
        parts.append("")
    return "\n".join(parts)


def render_3(store, sender, orders, tag, city):
    parts = [
        f"QUEUE SHEET folio {tag} / {city}",
        store,
        f"Reply-from {sender}",
        "Queue the customer e-mails. Transaction confirmations go out for cleared payments still unsent. Shipment confirmations go out for cartons that have left and are still unsent.",
        "",
    ]
    for order in orders:
        parts.append(" || ".join([
            order["order_mail"],
            order["ship_mail"],
            order["order_id"],
            order["customer_name"],
            order["customer_email"],
            order["pay_cue"],
            order["fulfill_cue"],
            order["carrier_cue"],
            order["tracking_number"],
        ]))
        parts.append(goods_clause(order, 3) + ".")
        parts.append(order["note"])
        parts.append("")
    return "\n".join(parts)


def render_4(store, sender, orders, tag, city):
    parts = [
        f"Forwarded desk note, folio {tag}, {city} window",
        f"From: {sender}",
        f"Shop: {store}",
        "From the registers below, draft the confirmation e-mail for every completed sale that has not been mailed, and the shipment e-mail for every carton that has left when that notice has not been mailed.",
        "",
    ]
    for order in orders:
        parts.append(f"> sale {order['order_id']}")
        parts.append(f"> person {order['customer_name']}")
        parts.append(f"> address {order['customer_email']}")
        parts.append(f"> gateway {order['pay_cue']}")
        parts.append(f"> dock {order['fulfill_cue']}")
        parts.append(f"> haul {order['carrier_cue']}")
        parts.append(f"> waybill {order['tracking_number']}")
        parts.append(f"> {order['ship_mail']}")
        parts.append(f"> {order['order_mail']}")
        parts.append("> " + goods_clause(order, 4) + ".")
        parts.append("> " + order["note"])
        parts.append("")
    return "\n".join(parts)


def render_5(store, sender, orders, tag, city):
    parts = [
        f"SELLER OPS LOG folio {tag}",
        f"{store} / mailbox {sender} / {city}",
        "Seller ops: deliver the order confirmation on completed transactions and deliver the shipment confirmation on cartons that have left. The log lines show which of those messages are still open.",
        "",
    ]
    for i, order in enumerate(orders, 1):
        parts.append(f"Entry {i} sale {order['order_id']}")
        parts.append(f"Reach {order['customer_name']} at {order['customer_email']}")
        parts.append(f"Flags first: {order['ship_mail']} and {order['order_mail']}")
        parts.append(f"Gateway {order['pay_cue']} / dock {order['fulfill_cue']} / haul {order['carrier_cue']} / waybill {order['tracking_number']}")
        parts.append(goods_clause(order, 5) + ".")
        parts.append(order["note"])
        parts.append("")
    return "\n".join(parts)


def render_6(store, sender, orders, tag, city):
    parts = [
        f"FOLDER STACK folio {tag}",
        f"{city} mail desk for {store}",
        f"Messages leave as {sender}",
        "Hand-off for the mail desk. Send the transaction e-mail where the charge is complete and the order log is open. Send the shipment e-mail where the carton has left and the ship log is open.",
        "",
    ]
    for order in orders:
        parts.append(f"---- folder {order['order_id']} ----")
        parts.append(f"Waybill {order['tracking_number']} under haul {order['carrier_cue']} while the dock says {order['fulfill_cue']}.")
        parts.append(f"{order['order_mail']} sits beside {order['ship_mail']}.")
        parts.append(f"Buyer {order['customer_name']} / {order['customer_email']} / gateway {order['pay_cue']}.")
        parts.append(goods_clause(order, 6) + ".")
        parts.append(order["note"])
        parts.append("")
    return "\n".join(parts)


def render_7(store, sender, orders, tag, city):
    parts = [
        f"PASTE FROM THE SELLER GRID folio {tag}",
        f"House {store}",
        f"Outbound address on the grid is {sender}",
        f"Grid kept at the {city} bench",
        "This export is the source for customer confirmations. Confirm the completed transaction by e-mail when that log is open. Confirm the carton movement by e-mail when the carton has left and that log is open.",
        "",
    ]
    for order in orders:
        parts.append("\t".join([
            order["order_id"],
            order["ship_mail"],
            order["order_mail"],
            order["customer_email"],
            order["customer_name"],
            order["fulfill_cue"],
            order["pay_cue"],
            order["tracking_number"],
            order["carrier_cue"],
            goods_clause(order, 7),
        ]))
        parts.append(order["note"])
    parts.append("")
    return "\n".join(parts)


def render_8(store, sender, orders, tag, city):
    parts = [
        f"DOCK DOOR PACKET folio {tag}",
        f"Door crew, {city}",
        store,
        f"Customer mail is sent from {sender}",
        "Do not mail from memory. Read each order, then send the missing confirmation of the completed charge and the missing confirmation of the carton that has left.",
        "",
    ]
    for order in orders:
        parts.append(f"WAYBILL {order['tracking_number']}")
        parts.append(f"Haul line {order['carrier_cue']} / dock line {order['fulfill_cue']} / sale {order['order_id']}")
        parts.append(f"Charge line {order['pay_cue']}")
        parts.append(f"Buyer line {order['customer_name']} {order['customer_email']}")
        parts.append(f"Notice line {order['order_mail']} / {order['ship_mail']}")
        parts.append(goods_clause(order, 8) + ".")
        parts.append(order["note"])
        parts.append("")
    return "\n".join(parts)


def render_9(store, sender, orders, tag, city):
    parts = [
        f"CLOSING CHECK folio {tag} ({city})",
        f"{sender} is the from line for {store}",
        "Closing checklist: e-mail the buyer about a completed transaction if that notice is still open, and e-mail the buyer about the carton if that notice is still open and the carton has left.",
        "",
    ]
    for order in orders:
        parts.append(f"Left margin: {order['customer_name']} | {order['customer_email']} | {order['order_id']} | gateway {order['pay_cue']} | {order['order_mail']}")
        parts.append(f"Right margin: dock {order['fulfill_cue']} | haul {order['carrier_cue']} | waybill {order['tracking_number']} | {order['ship_mail']}")
        parts.append(goods_clause(order, 9) + ".")
        parts.append(order["note"])
        parts.append("")
    return "\n".join(parts)


RENDERERS = [render_0, render_1, render_2, render_3, render_4, render_5, render_6, render_7, render_8, render_9]


def build_rows(seed, per_task):
    rows = []
    for row in range(per_task):
        store, sender, prefix = STORES[row % len(STORES)]
        plan = PLANS[row % len(PLANS)]
        pool = list(NAMES)
        names = [pool.pop(pick(seed, f"name-{row}-{slot}", len(pool))) for slot in range(len(plan))]
        fancy = row % 2 == 1
        orders = [
            build_order(seed, row, slot, kind, prefix, CATALOGS[prefix], names[slot], fancy)
            for slot, kind in enumerate(plan)
        ]
        text = RENDERERS[row % len(RENDERERS)](store, sender, orders, folio_tag(seed, row), CITIES[row % len(CITIES)])
        facts = {"store_name": store, "from_address": sender, "orders": [public_order(order) for order in orders]}
        rows.append({
            "id": f"v-t144-{row:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
