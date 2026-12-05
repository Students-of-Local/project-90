import argparse
import hashlib
import json


def digest(seed, n, step):
    raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    for _ in range(step):
        raw = hashlib.sha256(raw).digest()
    return raw


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.step = 1

    def integer(self, modulo):
        raw = digest(self.seed, self.n, self.step)
        self.step += 1
        return int.from_bytes(raw[:8], "big") % modulo


CATS = ["office_supplies", "travel", "software", "utilities"]

DESCS = {
    "office_supplies": [
        "Copy paper reams for the print room",
        "Black toner cartridge, high yield",
        "Letterhead stationery order",
        "Recycled paper for the front desk",
        "Cyan toner for the plotter",
        "Conference stationery pack",
        "Heavy bond paper for letterhead",
        "Magenta toner drum",
    ],
    "travel": [
        "Round trip airfare to Pinehaven",
        "Client hotel folio, two nights",
        "Reimbursed mileage for plant visits",
        "Change fee on the Pinehaven airfare",
        "Airport hotel, one night",
        "Mileage to the satellite clinic",
        "Coach airfare, return leg",
        "Hotel tax on the conference stay",
    ],
    "software": [
        "Seat license renewal for the design group",
        "Analytics subscription, monthly",
        "Project tracker saas fee",
        "Extra license seats",
        "Cloud storage subscription",
        "CRM saas seats for sales",
        "Plugin license, annual",
        "Map tool subscription",
    ],
    "utilities": [
        "Main office electric bill",
        "Break room water delivery",
        "Branch internet circuit",
        "Warehouse electric service",
        "Cooler water for the lab",
        "Failover internet line",
        "Parking lot electric charges",
        "Lab water service",
    ],
}

CREDIT = {
    "office_supplies": "Credit memo for returned toner",
    "travel": "Credit memo for cancelled airfare",
    "software": "Credit memo for unused license seats",
    "utilities": "Credit memo for overbilled electric",
}

VENDORS = {
    "office_supplies": ["Harbor Desk Supply", "Pine Street Goods", "Lumen Office Goods", "Tidewater Desk Co"],
    "travel": ["Skyline Trip Group", "Cobalt Journeys", "Meridian Trip Desk", "Larkspur Trips"],
    "software": ["Brightwave Systems", "Quillon Cloud", "Nimbus Works", "Parallax Digital"],
    "utilities": ["Northgate Power", "Clearwell Service", "Summit Wire Co", "Pioneer Wire Co"],
}

ENTITIES = [
    "Cedar Ridge Distribution",
    "Blue Mesa Clinics",
    "Alder Point Logistics",
    "Fernhill Dental Group",
    "Oakmoor Builders",
    "Sable Creek Foods",
    "Westbrook Civic Supply",
    "Harrow Lane Clinics",
]

PEOPLE = [
    "R. Okonkwo",
    "M. Lindholm",
    "T. Alvarez",
    "S. Nakamura",
    "J. Brennan",
    "P. Dlamini",
    "A. Petrov",
    "C. Moreau",
]

SITES = ["north plant", "east clinic", "river warehouse", "downtown office", "south yard"]

REFS = ["KDM", "QRT", "MNP", "BWL", "HSC", "YJF"]

PREFIX = ["JE", "BK", "SL", "CR", "GL", "APB", "REG", "EXP", "PAY", "COD"]

RULES = [
    "Lines that mention paper, toner or stationery are coded to account 6100.",
    "Lines that mention airfare, hotel or mileage are coded to account 6200.",
    "Lines that mention license, subscription or saas are coded to account 6300.",
    "Lines that mention electric, water or internet are coded to account 6400.",
]

COUNTS = [2, 6, 1, 8, 3, 4, 5, 3, 4, 2]
STYLES = [
    (False, False, False),
    (True, True, True),
    (False, True, False),
    (True, False, True),
    (True, True, False),
    (False, False, True),
    (True, False, False),
    (False, True, True),
    (True, True, True),
    (False, False, False),
]
CREDIT_ROWS = {1, 4, 8}
LABELS = "ABCDEFGH"
QUARTERS = (0, 25, 50, 75)


def with_commas(whole):
    if len(whole) <= 3:
        return whole
    parts = []
    while len(whole) > 3:
        parts.append(whole[-3:])
        whole = whole[:-3]
    parts.append(whole)
    return ",".join(reversed(parts))


def fmt_amt(value, commas, dollar, cents):
    neg = value < 0
    mag = -value if neg else value
    if type(mag) is float or cents:
        body = f"{mag:.2f}"
    else:
        body = str(int(mag))
    if commas:
        whole, dot, frac = body.partition(".")
        body = with_commas(whole) + (dot + frac if dot else "")
    if dollar and neg:
        return "$" + "-" + body
    if neg:
        return "-" + body
    if dollar:
        return "$" + body
    return body


def cents_to_number(cents):
    sign = -1 if cents < 0 else 1
    mag = -cents if cents < 0 else cents
    whole, rem = divmod(mag, 100)
    if rem == 0:
        number = whole
    elif rem == 25:
        number = whole + 0.25
    elif rem == 50:
        number = whole + 0.5
    else:
        number = whole + 0.75
    if sign < 0:
        number = -number
    return number


def pick_amount(bag, forbidden, negative, floor, rem=None):
    dollars = floor + bag.integer(12000)
    if rem is None:
        rem = QUARTERS[bag.integer(4)]
    base = dollars * 100 + rem
    for bump in range(400):
        mag = base + bump * 100
        signed = -mag if negative else mag
        if mag in forbidden or signed in forbidden:
            continue
        forbidden.add(mag)
        forbidden.add(-mag)
        return cents_to_number(signed)
    raise RuntimeError("no amount")


def take_desc(bag, cat, used):
    pool = [desc for desc in DESCS[cat] if desc not in used]
    desc = pool[bag.integer(len(pool))]
    used.add(desc)
    return desc


def rules_text(bag):
    rules = list(RULES)
    for i in range(len(rules) - 1, 0, -1):
        j = bag.integer(i + 1)
        rules[i], rules[j] = rules[j], rules[i]
    return " ".join(rules)


def shown(ctx, value):
    return fmt_amt(value, ctx["commas"], ctx["dollar"], ctx["cents"])


def finish(parts):
    return "\n".join(parts) + "\n"


def lay_worksheet(ctx):
    rows = [
        f"{ln['vendor']}    {ln['description']}    {shown(ctx, ln['amount'])}"
        for ln in ctx["lines"]
    ]
    parts = [
        "ACCOUNTS PAYABLE CODING WORKSHEET",
        f"Company {ctx['entity']} at the {ctx['site']}",
        f"Coder {ctx['person']}",
        f"Queue token {ctx['tag']}",
        f"Cross ref {ctx['ref']}",
        "",
        "Company procedure for coding source documents",
        ctx["rules"],
        "",
        f"Journal slip {ctx['doc']}",
        f"Books period {ctx['period']}",
        "",
        "Payee    Item bought    Extended USD",
        *rows,
        "",
        "Code the source documents on this worksheet according to the company procedures.",
        "Code only the charge lines printed on this page.",
    ]
    if ctx["credit"]:
        parts.append("A credit line keeps the minus sign tight against the digits.")
    return finish(parts)


def lay_mail(ctx):
    bits = []
    for i, ln in enumerate(ctx["lines"]):
        bits.append(
            f"Invoice {LABELS[i]} from {ln['vendor']} prints {ln['description']}, extended {shown(ctx, ln['amount'])}."
        )
    parts = [
        "MAIL FROM THE CODING DESK",
        f"From: {ctx['person']}",
        f"To: document coding, {ctx['entity']}",
        f"Site: {ctx['site']}",
        f"Mail token {ctx['tag']}",
        f"Cross ref {ctx['ref']}",
        "",
        "Procedure posted at the coding desk",
        ctx["rules"],
        "",
        (
            "Please code these vendor documents according to the company procedures quoted above, "
            f"then post slip {ctx['doc']} in books period {ctx['period']}."
        ),
        "",
        *bits,
    ]
    if ctx["credit"]:
        parts.append("One invoice is a credit, so keep the minus sign tight against the digits.")
    parts.append(f"Reply to {ctx['person']} when the documents are coded.")
    return finish(parts)


def lay_flat(ctx):
    recs = [
        f"REC;{ln['vendor']};{ln['description']};{shown(ctx, ln['amount'])}"
        for ln in ctx["lines"]
    ]
    parts = [
        "FLAT BATCH FOR THE CODING DESK",
        f"entity;{ctx['entity']}",
        f"site;{ctx['site']}",
        f"coder;{ctx['person']}",
        f"token;{ctx['tag']}",
        f"ref;{ctx['ref']}",
        f"slip;{ctx['doc']}",
        f"books;{ctx['period']}",
        "procedure;" + ctx["rules"],
        *recs,
        "",
        "Code the documents in this batch according to the company procedures.",
        "The REC rows are the only charge lines.",
    ]
    return finish(parts)


def lay_split(ctx):
    rows = [
        f"Extended {shown(ctx, ln['amount'])} // payee {ln['vendor']} // item {ln['description']}"
        for ln in ctx["lines"]
    ]
    parts = [
        "SPLIT CODING FORM",
        f"Prepared by {ctx['person']} for {ctx['entity']}",
        f"Where: {ctx['site']}",
        f"Form token {ctx['tag']}",
        f"Cross ref {ctx['ref']}",
        "",
        *rows,
        "",
        f"Posting target slip {ctx['doc']} books period {ctx['period']}",
        "Procedure the form is coded under",
        ctx["rules"],
        "Code the listed documents according to the company procedures printed above.",
    ]
    if ctx["credit"]:
        parts.append("Read a leading minus as a credit against that payee.")
    return finish(parts)


def lay_footer(ctx):
    bits = [
        f"({LABELS[i]}) {ln['vendor']} supplied {ln['description']} billed {shown(ctx, ln['amount'])}"
        for i, ln in enumerate(ctx["lines"])
    ]
    parts = [
        "FOOTNOTE CODING NOTE",
        f"{ctx['entity']} asked {ctx['person']} to code the packet from the {ctx['site']}.",
        f"Note token {ctx['tag']} / cross ref {ctx['ref']}",
        "",
        "Charge lines follow. Identifiers and the company procedures sit at the foot so the coder reads the lines first.",
        "",
        *bits,
        "",
    ]
    if ctx["credit"]:
        parts.append("A billed figure with a minus is money coming back.")
    parts.extend([
        "Code the attached documents according to the company procedures at the foot of this note.",
        f"Slip to post: {ctx['doc']}",
        f"Books period to use: {ctx['period']}",
        "Company procedure (read before posting)",
        ctx["rules"],
    ])
    return finish(parts)


def lay_bills(ctx):
    lines = ctx["lines"]
    if len(lines) == 1:
        chunks = [("Vendor bill", lines)]
    else:
        mid = (len(lines) + 1) // 2
        chunks = [("North dock bill", lines[:mid]), ("South dock bill", lines[mid:])]
    blocks = []
    for title, chunk in chunks:
        blocks.append(title)
        for ln in chunk:
            blocks.append(
                f"    {ln['vendor']} supplied {ln['description']}    extended {shown(ctx, ln['amount'])}"
            )
        blocks.append("")
    parts = [
        "TWO-BILL CODING PACKET",
        f"Transmittal for {ctx['entity']}",
        f"Clerk {ctx['person']} at the {ctx['site']}",
        f"Packet token {ctx['tag']}",
        f"Cross ref {ctx['ref']}",
        f"Coding slip {ctx['doc']}",
        f"GL period {ctx['period']}",
        "",
        "Procedure covering the bills in this packet",
        ctx["rules"],
        "",
        *blocks,
        "Code the vendor documents in this packet according to the company procedures.",
    ]
    if ctx["credit"]:
        parts.append("If a dock bill shows a minus, code it as a credit on that same document.")
    return finish(parts)


def lay_register(ctx):
    rows = [
        f"{LABELS[i]} -- {ln['description']} -- {ln['vendor']} -- {shown(ctx, ln['amount'])} USD"
        for i, ln in enumerate(ctx["lines"])
    ]
    parts = [
        "PURCHASING REGISTER FOR CODING",
        f"Register kept for {ctx['entity']}",
        f"Buyer {ctx['person']}, location {ctx['site']}",
        f"Register token {ctx['tag']}",
        f"Cross ref {ctx['ref']}",
        "",
        "Procedure printed in the register header",
        ctx["rules"],
        "",
        f"Control {ctx['doc']}    close {ctx['period']}",
        "",
        "Row -- Item text -- Payee -- Extended USD",
        *rows,
        "",
        "Code the register documents according to the company procedures.",
        "Do not add a row that is not already in this register.",
    ]
    return finish(parts)


def lay_story(ctx):
    sentences = [
        f"The {ln['vendor']} invoice prints {ln['description']}, billed {shown(ctx, ln['amount'])}."
        for ln in ctx["lines"]
    ]
    story = " ".join(sentences)
    if ctx["credit"]:
        story += " Where the billed figure is negative, the vendor is returning money."
    parts = [
        "NARRATIVE CODING MEMO",
        f"To the coding clerk at {ctx['entity']}.",
        f"From {ctx['person']}, {ctx['site']}.",
        f"Story token {ctx['tag']}. Cross ref {ctx['ref']}.",
        "",
        "Procedure the memo is coded under",
        ctx["rules"],
        "",
        story,
        "",
        f"When the invoices are coded, file them on slip {ctx['doc']} for books period {ctx['period']}.",
        "Code the invoice documents according to the company procedures in this note.",
    ]
    return finish(parts)


def lay_night(ctx):
    rows = [
        f"* {ln['description']} // {ln['vendor']} // {shown(ctx, ln['amount'])}"
        for ln in ctx["lines"]
    ]
    parts = [
        "NIGHT PULL FOR DOCUMENT CODING",
        f"Pulled by {ctx['person']} for {ctx['entity']}.",
        f"Stack came from the {ctx['site']}.",
        f"Pull token {ctx['tag']}",
        f"Cross ref {ctx['ref']}",
        "Coffee stain on the corner. The clerk retyped the charge lines underneath.",
        "A blank rider page has no charge lines.",
        "",
        f"Control {ctx['doc']} goes with books period {ctx['period']}.",
        "",
        *rows,
        "",
    ]
    if ctx["credit"]:
        parts.append("A star line whose figure begins with a minus is a credit pulled from the stack.")
    parts.extend([
        "Procedure taped to the night clipboard",
        ctx["rules"],
        "Code the pulled documents according to the company procedures.",
    ])
    return finish(parts)


def lay_card(ctx):
    rows = [
        f"{shown(ctx, ln['amount'])} :: {ln['vendor']} :: {ln['description']}"
        for ln in ctx["lines"]
    ]
    parts = [
        "STAMP CARD FOR DOCUMENT CODING",
        f"Entity {ctx['entity']}",
        f"Clerk {ctx['person']}",
        f"Desk {ctx['site']}",
        f"Card token {ctx['tag']}",
        f"Cross ref {ctx['ref']}",
        f"Slip {ctx['doc']}",
        f"Period {ctx['period']}",
        "",
        "Procedure stamped on the card",
        ctx["rules"],
        "",
        "Schedule follows. Each row leads with the extended figure.",
        *rows,
        "",
    ]
    if ctx["credit"]:
        parts.append("A figure that starts with a minus stays a credit on the card.")
    parts.append("Code the stamp-card documents according to the company procedures.")
    return finish(parts)


LAYOUTS = [
    lay_worksheet,
    lay_mail,
    lay_flat,
    lay_split,
    lay_footer,
    lay_bills,
    lay_register,
    lay_story,
    lay_night,
    lay_card,
]


def build(seed, n):
    seed = str(seed)
    bag = Bag(seed, n)
    raw0 = digest(seed, n, 0)
    tag = "".join("abcdefghijklmnopqrstuvwxyz"[b % 26] for b in raw0[:6])
    serial = 10000 + (int.from_bytes(raw0[6:10], "big") + n) % 90000
    year = 2024 + bag.integer(4)
    month = 1 + bag.integer(12)
    period = f"{year}-{month:02d}"
    doc = f"{PREFIX[n % 10]}-{serial}"
    forbidden = set()
    for item in (year, month, serial, 6100, 6200, 6300, 6400):
        forbidden.add(item * 100)
        forbidden.add(-item * 100)
    entity = ENTITIES[bag.integer(len(ENTITIES))]
    person = PEOPLE[bag.integer(len(PEOPLE))]
    site = SITES[bag.integer(len(SITES))]
    ref = REFS[bag.integer(len(REFS))] + "-" + REFS[bag.integer(len(REFS))]
    count = COUNTS[n % 10]
    commas, dollar, cents = STYLES[n % 10]
    floor = 1000 if commas else 32
    if n % 10 == 3:
        cats = [CATS[(n + offset) % 4] for offset in range(4)]
    else:
        cats = [CATS[n % 4]]
    while len(cats) < count:
        cats.append(CATS[bag.integer(4)])
    used = set()
    lines = []
    for index, cat in enumerate(cats):
        rem = QUARTERS[n % 4] if index == 0 else None
        lines.append(
            {
                "description": take_desc(bag, cat, used),
                "category": cat,
                "amount": pick_amount(bag, forbidden, False, floor, rem),
                "vendor": VENDORS[cat][bag.integer(len(VENDORS[cat]))],
            }
        )
    credit = n % 10 in CREDIT_ROWS
    if credit:
        lines[-1]["description"] = CREDIT[lines[-1]["category"]]
        lines[-1]["amount"] = pick_amount(bag, forbidden, True, max(floor, 1000), 50)
    for i in range(len(lines) - 1, 0, -1):
        j = bag.integer(i + 1)
        lines[i], lines[j] = lines[j], lines[i]
    ctx = {
        "entity": entity,
        "person": person,
        "site": site,
        "ref": ref,
        "tag": tag,
        "doc": doc,
        "period": period,
        "rules": rules_text(bag),
        "lines": lines,
        "commas": commas,
        "dollar": dollar,
        "cents": cents,
        "credit": credit,
    }
    text = LAYOUTS[n % 10](ctx)
    facts = {
        "document_no": doc,
        "period": period,
        "lines": [
            {"description": ln["description"], "category": ln["category"], "amount": ln["amount"]}
            for ln in lines
        ],
    }
    return {"id": f"v-1056-{n:02d}", "sample_no": 1056, "input": text, "facts": facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n)))


if __name__ == "__main__":
    main()
