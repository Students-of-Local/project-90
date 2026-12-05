import argparse
import datetime
import hashlib
import json


def token(seed, n, tag):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return hashlib.sha256(base + b"|" + tag.encode()).digest()


def add_months(d, months):
    index = d.month - 1 + months
    year = d.year + index // 12
    month = index % 12 + 1
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    last = (nxt - datetime.timedelta(days=1)).day
    return datetime.date(year, month, min(d.day, last))


CUSTOMERS = [
    "Keeler Brant Analytical",
    "Marrowbone Glass Lab",
    "Two Rivers Metrology",
    "Old Canal Scientific Supply",
    "Bright Fork Process Labs",
    "Eastmill Calibration House",
    "Low Barn Optics",
    "Paper Birch Instruments",
    "Third Lock Assay Co",
    "Dry Stone Vacuum Works",
    "Little Spur Scientific",
    "Copperline Field Systems",
]
PRODUCTS = [
    "benchtop mass spectrometer",
    "helium leak sniffer",
    "orbital laboratory shaker",
    "biosafety cabinet",
    "inline carbon analyzer",
    "portable Raman unit",
    "nitrogen generator skid",
    "wafer inspection microscope",
    "dissolution bath",
    "glovebox gas purifier",
    "particle image velocimeter",
    "autotitrator stand",
]
PLANTS = [
    "Millford cage",
    "Granton clean room",
    "Sable Ridge dock",
    "Elk Station bench",
    "North pier stores",
    "West kiln yard",
    "Cedar vault",
    "Lantern switch house",
    "Red mesa cage",
    "Pine hall",
]
SITES = [
    "Millford lab campus",
    "Granton research park",
    "Elk Bay instrument room",
    "Sable Ridge pilot plant",
    "Westford assay hall",
    "Red mesa field station",
    "Pine switch laboratory",
    "Lantern yard stores",
    "Cedar vault annex",
    "North pier quality lab",
]
ATTN = [
    "receiving desk",
    "lab stores",
    "purchasing window",
    "instrument room",
    "buyer desk",
    "scientific stores",
    "qa intake",
    "calibration cage",
    "principal office",
    "service library",
]
LANES = [
    "alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel",
    "india", "juliet", "kilo", "lima", "mike", "november", "oscar", "papa",
]


def shuffled(seed, tag, pool):
    keyed = []
    for i, item in enumerate(pool):
        raw = hashlib.sha256(f"{seed}-{i}".encode()).digest()
        keyed.append((hashlib.sha256(raw + tag.encode()).digest(), i, item))
    keyed.sort()
    return [item for _, _, item in keyed]


def nth(pool, n):
    if n < len(pool):
        return pool[n]
    extra = LANES[((n // len(pool)) - 1) % len(LANES)]
    return pool[n % len(pool)] + " " + extra


def scenario(kind, year):
    if kind == 0:
        return (
            datetime.date(year, 6, 15), 0, datetime.date(year, 1, 31), 1,
            datetime.date(year - 1, 12, 20), datetime.date(year, 3, 31), 1,
        )
    if kind == 1:
        return (
            datetime.date(2024, 2, 27), 2, datetime.date(2024, 1, 31), 1,
            datetime.date(2024, 2, 28), datetime.date(2024, 3, 31), 6,
        )
    if kind == 2:
        wstart = datetime.date(year, 8, 31)
        return (
            datetime.date(year, 4, 4), 6, wstart, 6,
            add_months(wstart, 6), datetime.date(year, 5, 31), 4,
        )
    if kind == 3:
        wstart = datetime.date(year, 5, 31)
        return (
            datetime.date(year, 5, 20), 1, wstart, 3,
            add_months(wstart, 3) - datetime.timedelta(days=1),
            datetime.date(year, 10, 31), 1,
        )
    if kind == 4:
        wstart = datetime.date(year, 9, 2)
        return (
            datetime.date(year, 1, 8), 200, wstart, 5,
            add_months(wstart, 5) - datetime.timedelta(days=1) + datetime.timedelta(days=40),
            datetime.date(year, 2, 2), 7,
        )
    if kind == 5:
        order = datetime.date(year, 3, 3)
        wstart = order + datetime.timedelta(days=30)
        return (
            order, 400, wstart, 9, wstart - datetime.timedelta(days=12),
            datetime.date(year, 12, 31), 2,
        )
    if kind == 6:
        wstart = datetime.date(year, 11, 11)
        return (
            datetime.date(year, 7, 7), 14, wstart, 13,
            wstart + datetime.timedelta(days=40), datetime.date(year, 1, 31), 1,
        )
    if kind == 7:
        wstart = datetime.date(year, 1, 15)
        return (
            datetime.date(year, 1, 31), 1, wstart, 2,
            add_months(wstart, 2) - datetime.timedelta(days=1),
            datetime.date(year, 4, 30), 11,
        )
    if kind == 8:
        wstart = datetime.date(year, 2, 28)
        return (
            datetime.date(year, 6, 1), 90, wstart, 17,
            add_months(wstart, 17), datetime.date(year + 1, 1, 15), 15,
        )
    order = datetime.date(year, 10, 10)
    return (
        order, 8, order + datetime.timedelta(days=45), 4, order,
        datetime.date(year, 8, 8), 9,
    )


def span_days(n):
    return f"{n} calendar day" if n == 1 else f"{n} calendar days"


def span_months(n):
    return f"{n} month" if n == 1 else f"{n} months"


def away(start, banned):
    found = start
    while found in banned:
        found = found + datetime.timedelta(days=9)
    return found


def context(seed, n, kind, customer, product):
    year = 2024 + (token(seed, n, "year")[0] % 4)
    order, lead, wstart, wm, as_of, cstart, cm = scenario(kind, year)
    delivery = order + datetime.timedelta(days=lead)
    banned = {
        order, wstart, as_of, cstart, delivery,
        add_months(wstart, wm), add_months(wstart, wm) - datetime.timedelta(days=1),
        add_months(cstart, cm), add_months(cstart, cm) - datetime.timedelta(days=1),
    }
    quote = away(order - datetime.timedelta(days=17), banned)
    banned = set(banned)
    banned.add(quote)
    dock = away(order + datetime.timedelta(days=11), banned)
    banned.add(dock)
    huddle = away(as_of - datetime.timedelta(days=6), banned)
    price_val = 12000 + int.from_bytes(token(seed, n, "price")[:3], "big") % 70000
    po = str(10000 + int.from_bytes(token(seed, n, "po")[:2], "big") % 50000)
    facts = {
        "customer_name": customer,
        "product_name": product,
        "order_date": order.isoformat(),
        "lead_time_days": lead,
        "service_contract_start": cstart.isoformat(),
        "service_contract_months": cm,
        "warranty_start": wstart.isoformat(),
        "warranty_months": wm,
        "as_of_date": as_of.isoformat(),
    }
    extra = {
        "plant": PLANTS[token(seed, n, "plant")[0] % len(PLANTS)],
        "site": SITES[token(seed, n, "site")[0] % len(SITES)],
        "attn": ATTN[token(seed, n, "attn")[0] % len(ATTN)],
        "price": f"${price_val:,}",
        "po": po,
        "quote": quote.isoformat(),
        "dock": dock.isoformat(),
        "huddle": huddle.isoformat(),
        "lead_phrase": span_days(lead),
        "wm_phrase": span_months(wm),
        "cm_phrase": span_months(cm),
    }
    return facts, extra


def t0(f, x):
    return (
        f"{x['plant'].upper()} FINISHED-GOODS RELEASE\n"
        "Cage packet for a customer notice. The call is about the estimated delivery schedule "
        "on an instrument already sitting on a pallet. The service contract slip and the warranty "
        "card are clipped to the same jacket. A wished-for dock and an older quote are stamped void.\n"
        f"Void dock {x['dock']}. Void quote {x['quote']}. Internal huddle {x['huddle']}.\n"
        f"Sold-to account {f['customer_name']}. Catalog line {f['product_name']}.\n"
        f"Order date {f['order_date']} is the booking. The schedule cell shows {x['lead_phrase']} "
        f"because finished goods are already at {x['plant']}.\n"
        "WARRANTY CARD\n"
        f"The warranty begins on {f['warranty_start']}. That date is the guarantee clock, separate from "
        f"the transit span. Warranty term, as printed on the card, runs {x['wm_phrase']}.\n"
        "SERVICE CONTRACT SLIP\n"
        f"The service contract opens on {f['service_contract_start']}. "
        f"Service contract term, as written on the slip, covers {x['cm_phrase']}.\n"
        f"Write the customer notice on {f['as_of_date']}.\n"
        f"Attention {x['attn']} at {x['site']}. Air ride van. House account. Jacket {x['po']}. "
        f"Extended price {x['price']}. Two units. The serial plate is still blank, and receiving "
        "has not signed the cage copy.\n"
    )


def t1(f, x):
    return (
        f"From: order desk, {x['plant']}\n"
        "To: field representative\n"
        f"Subject: service contract question from {f['customer_name']}\n"
        "\n"
        "Use this thread for the note the buyer is waiting on. Lead with the service contract, then "
        "the estimated delivery schedule and the warranty. The quote date and the wished-for dock are "
        "not booking facts.\n"
        f"Quote drafted {x['quote']}. Wished-for dock {x['dock']}. Huddle held {x['huddle']}.\n"
        f"\n{f['customer_name']} placed the {f['product_name']} on the order date {f['order_date']}.\n"
        f"Build and transit on this booking take {x['lead_phrase']}.\n"
        f"The service contract opens on {f['service_contract_start']}, and the signed term covers {x['cm_phrase']}.\n"
        f"The warranty begins on {f['warranty_start']}. Read that as the guarantee clock, not as the ship promise. "
        f"The printed term runs {x['wm_phrase']}.\n"
        f"The buyer called on {f['as_of_date']}.\n"
        f"Copy {x['attn']}. Ship-to {x['site']}. Prepaid freight. Trace {x['po']}. Price line {x['price']}. "
        "One crate. The serial has not been assigned, and the quote crate count was struck.\n"
    )


def t2(f, x):
    return (
        "WARRANTY STATUS PULL\n"
        f"Desk: {x['plant']}. Ship-to: {x['site']}.\n"
        "The account wants the warranty position on the purchased instrument, together with the estimated "
        "delivery schedule and the service contract, so the notice is complete. Margin stamps were voided. "
        f"Quote {x['quote']}. Dock {x['dock']}. The huddle on {x['huddle']} did not amend the file.\n"
        f"Account {f['customer_name']} bought the {f['product_name']}. Order date {f['order_date']}.\n"
        f"Transit allowance on the booking is {x['lead_phrase']}.\n"
        f"The warranty begins on {f['warranty_start']} and is not the ship promise. The card runs {x['wm_phrase']}.\n"
        f"The service contract opens on {f['service_contract_start']}. The slip covers {x['cm_phrase']}.\n"
        f"This pull is dated {f['as_of_date']}.\n"
        f"Hand the notice to {x['attn']}. Jacket {x['po']}. House account. Extended price {x['price']}. "
        "Quoted as three crates, released as one. Serial plate pending. Freight bill not in the folder.\n"
    )


def t3(f, x):
    return (
        "INSTALL WORKSHEET\n"
        f"Prepare the customer reply on {f['as_of_date']} from this worksheet. The void quote {x['quote']} "
        f"and the wished-for dock {x['dock']} stay in the margin only. Huddle {x['huddle']} was internal.\n"
        f"Other particulars of the purchase: sold-to {f['customer_name']}, catalog line {f['product_name']}, "
        f"order date {f['order_date']}, ship-to {x['site']}, plant {x['plant']}.\n"
        "ESTIMATED DELIVERY SCHEDULE\n"
        f"Manufacturing queue holds {x['lead_phrase']} after the order date. Keep the warranty date out of that schedule.\n"
        "WARRANTY\n"
        f"The warranty begins on {f['warranty_start']}. Warranty term runs {x['wm_phrase']}.\n"
        "SERVICE CONTRACT\n"
        f"The service contract opens on {f['service_contract_start']}. "
        f"Contract coverage on the worksheet is {x['cm_phrase']}.\n"
        f"Route via {x['attn']}. Jacket {x['po']}. Extended price {x['price']}. White glove truck. "
        "One instrument. Serial assigned only after install, which has not happened.\n"
    )


def t4(f, x):
    return (
        "PROJECT SCHEDULE NARRATIVE\n"
        f"Long-build file at {x['plant']} for a notice about the estimated delivery schedule. "
        "The service contract and the warranty are appended because the buyer asked for them on the same call. "
        f"Strike the quote {x['quote']}, the wished-for dock {x['dock']}, and the huddle {x['huddle']}.\n"
        f"Purchaser {f['customer_name']}. The purchased product is the {f['product_name']}. "
        f"Order date {f['order_date']}.\n"
        f"The project bar counts {x['lead_phrase']} of build and transit. That span is the delivery schedule. "
        "It is not the guarantee clock.\n"
        f"The warranty begins on {f['warranty_start']}. Parts coverage runs {x['wm_phrase']}.\n"
        f"The service contract opens on {f['service_contract_start']}. Depot labor on the agreement covers {x['cm_phrase']}.\n"
        f"The file was opened for the customer on {f['as_of_date']}.\n"
        f"Send through {x['attn']} at {x['site']}. Jacket {x['po']}. Price line {x['price']}. "
        "Custom skid, prepaid freight, serial assigned at final test. The test log is still open.\n"
    )


def t5(f, x):
    return (
        "EARLY INQUIRY NOTE\n"
        f"Questions arrived on {f['as_of_date']}. Inform the customer of the estimated delivery schedule, "
        "the service contract, the warranty, and the identity of the purchased product. "
        f"Void dates in the folder: quote {x['quote']}, dock {x['dock']}, huddle {x['huddle']}.\n"
        f"Buyer {f['customer_name']} ordered the {f['product_name']} with order date {f['order_date']}.\n"
        f"Inside sales logged {x['lead_phrase']} of lead time on the booking.\n"
        f"The warranty begins on {f['warranty_start']}. The folio runs {x['wm_phrase']}. "
        "That clock is not a ship promise.\n"
        f"The service contract opens on {f['service_contract_start']}. The folder covers {x['cm_phrase']}.\n"
        f"Desk {x['plant']}. Attention {x['attn']}. Destination {x['site']}. Trace {x['po']}. "
        f"Extended price {x['price']}. One skid. Serial still open. The freight bill has not been cut.\n"
    )


def t6(f, x):
    return (
        f"BRIEFING AGENDA for {f['customer_name']}\n"
        f"Day of the briefing {f['as_of_date']}. Plant {x['plant']}. Room contact {x['attn']}.\n"
        "Walk the account through four items: other particulars of the purchased product, the estimated "
        "delivery schedule, the service contract, and the warranty. Leave the void quote, the wished-for dock, "
        f"and the huddle out of the spoken note ({x['quote']}, {x['dock']}, {x['huddle']}).\n"
        f"Product on the purchase: {f['product_name']}. Order date {f['order_date']}. Ship-to {x['site']}.\n"
        f"The Gantt bar is {x['lead_phrase']} long and is the only delivery schedule on this agenda.\n"
        f"Service contract section: opens on {f['service_contract_start']} and the care block covers {x['cm_phrase']}.\n"
        f"Warranty section: begins on {f['warranty_start']}, separate from the Gantt bar, and runs {x['wm_phrase']}.\n"
        f"Jacket {x['po']}. Extended price {x['price']}. Customer pickup. One unit. Serial plate pending. "
        "A draft slide used the quote date and was pulled from the deck.\n"
    )


def t7(f, x):
    return (
        "PURCHASE ACKNOWLEDGEMENT\n"
        f"Letter date {f['as_of_date']}. This acknowledgement is what the representative uses to inform "
        f"{f['customer_name']} of the purchase itself, the estimated delivery schedule, the service contract, "
        f"and the warranty. The quote {x['quote']} and the wished-for dock {x['dock']} are stamped void. "
        f"Huddle {x['huddle']} is not part of the letter.\n"
        "LINE  ITEM  BOOKED\n"
        f"A  {f['product_name']}  booked {f['order_date']}\n"
        f"Ship planning entered {x['lead_phrase']} on the booking. That entry is the delivery schedule.\n"
        f"The service contract opens on {f['service_contract_start']} for a written term of {x['cm_phrase']}.\n"
        f"The warranty begins on {f['warranty_start']}, which is the guarantee clock rather than the ship promise, "
        f"for a written term of {x['wm_phrase']}.\n"
        f"Origin {x['plant']}. Destination {x['site']}. Attention {x['attn']}. Jacket {x['po']}. "
        f"Extended price {x['price']}. Bill to open account. One instrument. Serial not on the letter.\n"
    )


def t8(f, x):
    return (
        f"SERVICE DESK HANDOFF at {x['plant']}\n"
        f"[morning] coordinator: {f['customer_name']} is owed a notice on the purchased {f['product_name']}. "
        "Cover the warranty, the estimated delivery schedule, the service contract, and the product identity.\n"
        f"[late morning] planning: order date {f['order_date']}. The booking slate carries {x['lead_phrase']}. "
        f"Set aside {x['dock']} and {x['quote']}.\n"
        f"[after lunch] contracts clerk: the service contract opens on {f['service_contract_start']} "
        f"and the folder covers {x['cm_phrase']}.\n"
        f"[afternoon] warranty desk: the warranty begins on {f['warranty_start']} and the folio runs {x['wm_phrase']}. "
        "That clock is not the ship promise.\n"
        f"[close of day] coordinator: handoff dated {f['as_of_date']}. Send it to {x['attn']} at {x['site']}. "
        f"Jacket {x['po']}. Price line {x['price']}. Huddle {x['huddle']} stayed internal. "
        "One instrument. Prepaid freight. Serial still open.\n"
    )


def t9(f, x):
    return (
        "SAME-DAY CALL PREP\n"
        f"The inquiry landed on {f['as_of_date']}. Use the booking, not the void quote {x['quote']}, "
        f"the wished-for dock {x['dock']}, or the huddle {x['huddle']}, when you inform the customer "
        "of the estimated delivery schedule, the service contract, the warranty, and the product they bought.\n"
        f"From the booked day, count {x['lead_phrase']} for the estimated delivery schedule.\n"
        f"Order date {f['order_date']}. Purchaser {f['customer_name']}. "
        f"The purchased product is the {f['product_name']}.\n"
        f"Service contract block: opens {f['service_contract_start']} and lasts {x['cm_phrase']}.\n"
        f"Warranty block: begins {f['warranty_start']} and lasts {x['wm_phrase']}. "
        "Keep that block off the delivery schedule.\n"
        f"Prep desk {x['plant']}. Listener {x['attn']}. Site {x['site']}. Jacket {x['po']}. "
        f"Extended price {x['price']}. Ground freight. One unit. Receiving still has the serial line blank, "
        "and the quote crate count was crossed out.\n"
    )


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def rows(seed, per_task):
    customers = shuffled(seed, "customers", CUSTOMERS)
    products = shuffled(seed, "products", PRODUCTS)
    found = []
    seen = set()
    for n in range(per_task):
        kind = n % 10
        facts, extra = context(seed, n, kind, nth(customers, n), nth(products, n))
        text = TEMPLATES[kind](facts, extra).rstrip() + "\n"
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            text = text + "Binder " + LANES[bump % len(LANES)] + ".\n"
            key = " ".join(text.lower().split())
            bump += 1
        seen.add(key)
        found.append({
            "id": f"v-t997-{n:02d}",
            "sample_no": 997,
            "input": text,
            "facts": facts,
        })
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in rows(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
