import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1184

PAIRS = [
    ("damage_claim", "damaged_goods"),
    ("credit_inquiry", "duplicate_charge"),
    ("billing_inquiry", "wrong_amount"),
    ("invoice", "missing_item"),
    ("service_complaint", "late_delivery"),
    ("damage_claim", "missing_item"),
    ("credit_inquiry", "wrong_amount"),
    ("billing_inquiry", "duplicate_charge"),
    ("invoice", "late_delivery"),
    ("service_complaint", "damaged_goods"),
]

DOC_CUES = {
    "damage_claim": ["damage claim", "damaged on arrival"],
    "credit_inquiry": ["credit inquiry", "credit request"],
    "billing_inquiry": ["billing inquiry", "billing question"],
    "invoice": ["invoice", "bill for"],
    "service_complaint": ["service complaint", "complaint about service"],
}

SUB_CUES = {
    "damaged_goods": ["arrived damaged", "damaged goods"],
    "duplicate_charge": ["charged twice", "duplicate charge"],
    "wrong_amount": ["wrong amount", "incorrect total"],
    "late_delivery": ["arrived late", "late delivery"],
    "missing_item": ["missing item", "not received"],
}

WINDOWS = [4, 8, 12, 17, 22, 28, 36, 42, 9, 90]

NAMES = [
    "Keene Brothers Wholesale",
    "Orchard Cart Cooperative",
    "Fourth Dock Provisions",
    "Sable and Wren Studio",
    "Plover Creek Dairy",
    "Yellow Lantern Books",
    "Hearthstone Tileworks",
    "Cinder Alley Printers",
    "Two Rivers Bindery",
    "North Annex Clinic",
    "Marrow Street Bakery",
    "Little Gauge Instruments",
    "Bright Hollow Nursery",
    "Copper Kettle Foods",
    "Elm Court Pharmacy",
    "Quiet Hour Outfitters",
    "Stonebridge Library Friends",
    "Red Wagon Catering",
    "Iron Lantern Lumber",
    "Blue Heron Textiles",
    "Fieldmouse Paper Co",
    "Summit Glass Works",
    "Lantern Goods LLC",
    "Prairie Wind Outfitters",
]

SKUS = [
    "bracket kits",
    "label stock",
    "copy paper",
    "cotton gloves",
    "toner bottles",
    "desk lamps",
    "packing tape",
    "pallet bins",
    "work aprons",
    "glass jars",
]

CITIES = [
    "Millford",
    "Cedar Dock",
    "Holly Ridge",
    "Quarry Bend",
    "Redford",
    "Low Street",
    "Bayfield",
    "Grant Hollow",
    "Maple Crossing",
    "West Annex",
]

DOC_SENTENCE = {
    "damage claim": "Prepare a damage claim before the driver pulls off the yard.",
    "damaged on arrival": "Prepare the carrier letter for freight damaged on arrival.",
    "credit inquiry": "Prepare a credit inquiry letter before the desk closes.",
    "credit request": "Prepare the letter for this credit request before the desk closes.",
    "billing inquiry": "Prepare a billing inquiry from the branch packet.",
    "billing question": "Prepare the written answer to this billing question.",
    "invoice": "Prepare the invoice from this packet, not from memory.",
    "bill for": "Prepare the paperwork and bill for the open order.",
    "service complaint": "Prepare a service complaint from the call notes.",
    "complaint about service": "Prepare the letter as a complaint about service.",
}

SUB_SENTENCE = {
    "arrived damaged": "Night crew wrote that the pallet arrived damaged and the corner boards were split.",
    "damaged goods": "Night crew tagged the skid damaged goods and left it by the door.",
    "charged twice": "The buyer says the card was charged twice for a single release.",
    "duplicate charge": "The buyer flagged a duplicate charge on the same release.",
    "wrong amount": "The bookkeeper circled a wrong amount on the freight line.",
    "incorrect total": "The bookkeeper says the footer is an incorrect total.",
    "arrived late": "The driver arrived late and the crew had already gone home.",
    "late delivery": "The store logged a late delivery after the crew had gone home.",
    "missing item": "The pick sheet shows a missing item the buyer never got.",
    "not received": "The second skid was not received and the seal strip was blank.",
}


def digest_int(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


def with_commas(whole):
    s = str(whole)
    groups = []
    while s:
        groups.append(s[-3:])
        s = s[:-3]
    return ",".join(reversed(groups))


def json_amount(cents):
    neg = cents < 0
    whole, frac = divmod(abs(cents), 100)
    if frac == 0:
        value = whole
    elif frac == 25:
        value = whole + 0.25
    elif frac == 50:
        value = whole + 0.5
    elif frac == 75:
        value = whole + 0.75
    else:
        value = whole + (frac / 100.0)
    return -value if neg else value


def money_text(cents, style):
    neg = cents < 0
    whole, frac = divmod(abs(cents), 100)
    if style in ("comma", "dollarcomma"):
        whole_s = with_commas(whole)
    else:
        whole_s = str(whole)
    body = whole_s + "." + f"{frac:02d}"
    if neg:
        if style in ("dollar", "dollarcomma"):
            return "$-" + body
        return "-" + body
    if style in ("dollar", "dollarcomma"):
        return "$" + body
    return body


def ordered_names(seed, count):
    idxs = list(range(len(NAMES)))
    for j in range(len(idxs) - 1, 0, -1):
        k = digest_int(seed, 4000 + j) % (j + 1)
        idxs[j], idxs[k] = idxs[k], idxs[j]
    return [NAMES[idxs[i % len(idxs)]] for i in range(count)]


def make_date(seed, i, days):
    h = digest_int(seed, 1100 + i)
    year = 2023 + (h % 4)
    month = 1 + ((h // 4) % 12)
    day = 1 + ((h // 48) % 28)
    if day == days:
        day = 1 if day == 28 else day + 1
    if month == days and days <= 12:
        month = 1 if month == 12 else month + 1
    return f"{year:04d}-{month:02d}-{day:02d}"


def make_ref(seed, i):
    h = digest_int(seed, 1200 + i)
    n = 10000 + (h % 90000)
    kind = i % 10
    if kind == 0:
        return f"DCK{n}"
    if kind == 1:
        return f"KRD{n}"
    if kind == 2:
        return f"MBX-{n}"
    if kind == 3:
        return f"IVL{n}"
    if kind == 4:
        return f"HSP-{n}"
    if kind == 5:
        return f"YRD{n}"
    if kind == 6:
        a = 1000 + (h % 9000)
        b = 1000 + (digest_int(seed, 1300 + i) % 9000)
        return f"CD-{a}-{b}"
    if kind == 7:
        return f"NMB{n}"
    if kind == 8:
        return f"GLW-{n}"
    return f"LFT{n}"


def amounts(seed, i):
    kind = i % 10
    days = WINDOWS[kind]
    h1 = digest_int(seed, 800 + i)
    h2 = digest_int(seed, 900 + i)

    def q(h, n):
        return (h % n) * 25

    if kind == 0:
        b = 120000 + q(h1, 4000)
        p = b
    elif kind == 1:
        b = 25000 + q(h1, 2000)
        p = 0
    elif kind == 2:
        b = 250000 + q(h1, 8000)
        p = b + 7500 + q(h2, 2000)
    elif kind == 3:
        b = 300000 + q(h1, 6000)
        p = (b // 3 // 25) * 25
        if p <= 0:
            p = 25
    elif kind == 4:
        b = 90000 + q(h1, 3000)
        p = b - (2500 + q(h2, 80))
        if p <= 0:
            p = 2500
    elif kind == 5:
        b = 1000000 + q(h1, 8000)
        p = (b // 2 // 25) * 25
    elif kind == 6:
        b = 40000 + q(h1, 2000)
        p = -(2500 + q(h2, 400))
    elif kind == 7:
        b = 150000 + (h1 % 2000) * 100 + 25
        p = 80000 + (h2 % 1500) * 100 + 75
    elif kind == 8:
        b = 525 + q(h1, 40)
        p = 125 + q(h2, 12)
        if p >= b:
            p = 100
    else:
        b = 500000 + q(h1, 10000)
        p = b - (75 + q(h2, 20))
        if p <= 0:
            p = b - 75
    if kind == 0:
        if abs(b) == days * 100:
            b += 25
        p = b
    else:
        if abs(b) == days * 100:
            b += 25
        if p == b or abs(p) == days * 100:
            p = p - 25 if p > 25 else p + 50
            if abs(p) == days * 100:
                p += 25
    return b, p


def pack(c):
    kind = c["kind"]
    b, p, d = c["billed"], c["paid"], c["days"]
    name, ref, date = c["name"], c["ref"], c["date"]
    qty, sku, city, bay = c["qty"], c["sku"], c["city"], c["bay"]
    doc, sub = c["doc_sentence"], c["sub_sentence"]
    if kind == 0:
        return "\n".join([
            f"MILLFORD CROSS-DOCK  bay {bay}",
            "Correspondence desk, night receiving. Carrier still at the door, engine running.",
            f"Account held by {name}.",
            f"File stamp {ref}.",
            f"Calendar day on the packet {date}.",
            sub,
            doc,
            f"Tally beside the dollars: {qty} cartons of {sku} for {city}. Ignore the pencil scratch.",
            f"The billed column reads {b} and the paid column reads {p}.",
            f"Yard clock they circled leaves {d} days to get the letter out.",
        ])
    if kind == 1:
        return "\n".join([
            "CALL RECORD  desk 214",
            f"Correspondence desk, phone unit, {city}. Hold music was still playing when the note was typed.",
            f"Caller spoke for {name}.",
            doc,
            sub,
            f"Pad number {ref}.",
            f"Ledger day they kept repeating {date}.",
            f"Handset note lists {b} for billed and lists {p} for paid.",
            f"The promise on the call keeps {d} days open.",
            f"Release on the pad: {qty} units of {sku}.",
        ])
    if kind == 2:
        return "\n".join([
            "WEST ANNEX INCOMING MAIL",
            f"Correspondence desk, branch mail, routed through {city}.",
            doc,
            f"Packet came from {name}.",
            sub,
            f"Mailroom stamp {ref}.",
            f"Footer date on their statement {date}.",
            f"Statement footer shows {b} for billed, while the remittance shows {p} for paid.",
            f"They want the written answer inside {d} days.",
            f"The envelope also listed {qty} cases of {sku}.",
        ])
    if kind == 3:
        return "\n".join([
            "PLANT BILLING BATCH",
            f"Correspondence desk, billing batch, plant side {city}, bench {bay}.",
            f"Job ticket {ref}.",
            f"Order day stamped on the batch {date}.",
            f"Batch is for {name}.",
            doc,
            sub,
            f"Turn the batch around before {d} days pass.",
            f"Batch charge carries {b} for billed.",
            f"Batch cash carries {p} for paid.",
            f"Pick count on the ticket is {qty} of {sku}.",
        ])
    if kind == 4:
        return "\n".join([
            "STORE HOTLINE SLIP",
            f"Correspondence desk, store hotline. Clerk in {city} took the call on bench {bay}.",
            f"Ship day they gave the hotline {date}.",
            f"Hotline pin {ref}.",
            f"Store account {name}.",
            sub,
            doc,
            f"On the screen, billed is recorded as {b}; paid is recorded as {p}.",
            f"Article they named: {qty} {sku}.",
            f"Supervisor note allows {d} days for the letter.",
        ])
    if kind == 5:
        return "\n".join([
            "NIGHT YARD EXCEPTION SHEET",
            f"Correspondence desk, night yard. Flood light out over bay {bay}.",
            f"Carrier stamp allows {d} days from the yard copy.",
            f"Consignee printed {name}.",
            f"Date written on the yard carbon {date}.",
            f"Yard copy no {ref}.",
            doc,
            sub,
            f"Carton count in grease pencil: {qty} of {sku}, lane toward {city}.",
            f"Carbon copy has the billed figure at {b} and the paid figure at {p}.",
        ])
    if kind == 6:
        return "\n".join([
            "CREDIT DESK EMAIL THREAD",
            f"Correspondence desk, credit mail. Printed from the {city} queue, not forwarded.",
            sub,
            doc,
            f"Date in the signature block {date}.",
            f"Writer signs as {name}.",
            f"Thread id {ref}.",
            f"Quoted billed figure {b} sits above quoted paid figure {p} in the thread.",
            f"Reply slot on the thread is marked {d} days out.",
            f"The attachment list names {qty} {sku}.",
        ])
    if kind == 7:
        return "\n".join([
            "PURCHASING REGISTER  page 3",
            f"Correspondence desk, purchasing. Page pulled for {city}, shelf {bay}.",
            f"Line count {qty} for {sku}.",
            f"Buyer of record {name}.",
            f"Desk timer for this page shows {d} days remaining.",
            f"Cell for paid holds {p}.",
            f"Register key {ref}.",
            f"Cell for billed holds {b}.",
            f"Register day printed in the corner {date}.",
            doc,
            sub,
        ])
    if kind == 8:
        return "\n".join([
            "DELIVERY LOG AND BILLING STRIP",
            f"Correspondence desk, outbound log. Truck left {city} after the lunch horn.",
            f"Departure day on the log {date}.",
            f"Mail-by line on the log says {d} days.",
            f"Log key {ref}.",
            f"Dispatch sheet records {p} as paid and records {b} as billed.",
            f"Stop name {name}.",
            sub,
            doc,
            f"Pieces on the stop: {qty} {sku}. Bay door {bay} was the load-out.",
        ])
    return "\n".join([
        "BRANCH MANAGER VOICE NOTE",
        f"Correspondence desk, branch line. Recording from {city}, typed by the night clerk at bench {bay}.",
        doc,
        f"Voice note asks for the letter while {d} days remain.",
        f"Adding-machine strip shows {p} as paid and shows {b} as billed.",
        f"Call day scribbled on the slip {date}.",
        f"Slip number {ref}.",
        sub,
        f"They mentioned {qty} {sku} before the tape ran out.",
        f"Manager named the account {name}.",
    ])


def build_row(seed, i, name):
    kind = i % 10
    doc, sub = PAIRS[kind]
    doc_cue = DOC_CUES[doc][digest_int(seed, 500 + i) % 2]
    sub_cue = SUB_CUES[sub][digest_int(seed, 600 + i) % 2]
    days = WINDOWS[kind]
    b_cents, p_cents = amounts(seed, i)
    styles = [
        "plain", "dollar", "dollarcomma", "comma", "dollar",
        "plain", "plain", "dollar", "plain", "dollarcomma",
    ]
    style = styles[kind]
    qty = 31 + (digest_int(seed, 720 + i) % 9)
    if qty == days:
        qty = 41
    ctx = {
        "kind": kind,
        "name": name,
        "ref": make_ref(seed, i),
        "date": make_date(seed, i, days),
        "billed": money_text(b_cents, style),
        "paid": money_text(p_cents, style),
        "days": days,
        "qty": qty,
        "sku": SKUS[digest_int(seed, 700 + i) % len(SKUS)],
        "city": CITIES[digest_int(seed, 710 + i) % len(CITIES)],
        "bay": "ABCDEFGH"[digest_int(seed, 730 + i) % 8],
        "doc_sentence": DOC_SENTENCE[doc_cue],
        "sub_sentence": SUB_SENTENCE[sub_cue],
    }
    facts = {
        "reference_number": ctx["ref"],
        "customer_name": name,
        "document_type": doc,
        "subject": sub,
        "amount_billed": json_amount(b_cents),
        "amount_paid": json_amount(p_cents),
        "invoice_date": ctx["date"],
        "response_window_days": days,
    }
    return {
        "id": f"v-t1184-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": pack(ctx),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    names = ordered_names(args.seed, args.per_task)
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i, names[i])))


if __name__ == "__main__":
    main()
