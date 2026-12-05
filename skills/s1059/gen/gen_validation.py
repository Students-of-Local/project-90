import argparse
import datetime
import hashlib
import json


SAMPLE_NO = 1059

CUES = {
    "utility": ("utility", "electric", "water", "gas"),
    "tax": ("tax", "assessment", "levy"),
    "vendor": ("invoice", "vendor", "supplier"),
}

SPECS = (
    ("electric", "utility"),
    ("tax", "tax"),
    ("supplier", "vendor"),
    ("water", "utility"),
    ("assessment", "tax"),
    ("vendor", "vendor"),
    ("gas", "utility"),
    ("levy", "tax"),
    ("invoice", "vendor"),
    ("utility", "utility"),
)

PAYEES = {
    "utility": (
        "North Fen Power Board",
        "Calder Lighting Works",
        "Pinion Civic Plant",
        "Redoak Lighting Works",
        "Marrow Creek District",
        "Harrow Field Works",
        "Westfen Civic Plant",
        "Orchard Street Plant",
        "Linden Power Cooperative",
        "Yarrow Municipal Works",
    ),
    "tax": (
        "Ashmere County Treasurer",
        "Sable Ridge Borough",
        "Pinion Civic Treasurer",
        "Westfen Civic Office",
        "Eastmere Borough Treasurer",
        "Dunn County Treasurer",
        "Fairhaven Borough Office",
        "Benton Civic Treasurer",
        "Old Mill Borough",
        "Port Sable Treasurer",
    ),
    "vendor": (
        "Bramble Office Goods",
        "Kelso Janitorial",
        "Fenton Cold Storage",
        "Linden Hardware",
        "Vellum Print Shop",
        "Copperline Parts",
        "Dunlow Stationery",
        "Millwright Components",
        "Northline Freight Desk",
        "Yarrow Bindery",
        "Harbor Lane Goods",
        "Quill and Press",
    ),
}

PREFIXES = {
    "utility": ("NFB", "CRK", "MRW", "HLB"),
    "tax": ("CTR", "ASR", "LVR", "TRN"),
    "vendor": ("SPL", "VND", "RMT", "POB"),
}

CITIES = (
    "North Fen",
    "Eastmere",
    "Hollis",
    "Dunn",
    "Calver",
    "Port Sable",
    "Redcliff",
    "Old Mill",
    "Fairhaven",
    "Benton",
    "Greyrock",
    "Larchmont",
    "Westford",
    "Oakdale",
    "Pinehurst",
    "Clearfield",
    "Brookside",
    "Mapleton",
    "Riverton",
    "Stonebridge",
)

STREETS = (
    "Cedar Lane",
    "Mill Road",
    "Depot Street",
    "Orchard Avenue",
    "Quarry Road",
    "Birch Path",
    "Market Street",
    "Canal Road",
    "Foundry Way",
    "Meadow Lane",
    "Elm Street",
    "Park Avenue",
    "Hill Road",
    "Station Road",
    "School Street",
)

PREPS = (
    "M Adler",
    "R Cho",
    "S Patel",
    "L Brooks",
    "K Nguyen",
    "D Okonkwo",
    "A Feldman",
    "J Ito",
    "C Berg",
    "N Shah",
    "P Alvarez",
    "T Brennan",
)

BATCHES = (
    "maple",
    "cedar",
    "birch",
    "alder",
    "holly",
    "spruce",
    "willow",
    "aspen",
    "poplar",
    "rowan",
    "laurel",
    "juniper",
    "chestnut",
    "hickory",
    "sycamore",
    "dogwood",
)

ITEMS = (
    "kraft mailers",
    "binder clips",
    "copy paper",
    "shipping crates",
    "floor wax",
    "label rolls",
    "packing tape",
    "manila folders",
    "ink cartridges",
    "pallet wrap",
)

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

MONEY_STYLES = (
    "dollarcomma",
    "plain",
    "dollar",
    "comma",
    "dollarcomma",
    "plain",
    "dollar",
    "comma",
    "dollarcomma",
    "plain",
)

RATES = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 5.0, 10.0)

FACT_KEYS = (
    "payee",
    "payment_category",
    "invoice_number",
    "base_amount",
    "discount_rate_percent",
    "late_fee_percent",
    "days_late",
    "check_date",
)


def sha_int(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, "big")


def pick(seed, n, options):
    return options[sha_int(seed, n) % len(options)]


def batch_name(i):
    first = BATCHES[i % len(BATCHES)]
    if i < len(BATCHES):
        return first
    second = BATCHES[(i // len(BATCHES)) % len(BATCHES)]
    return first + " " + second


def join(lines):
    return "\n".join(lines)


def templates():
    return (
        join([
            "<<PAYEE>>",
            "Occupant statement",
            "<<ADDR>>",
            "<<CITY>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "",
            "Service class: electric",
            "Meter prior <<PRIOR>>",
            "Meter present <<CURR>>",
            "Use <<UNITS>>",
            "",
            "Energy <<LINE1>>",
            "Delivery <<LINE2>>",
            "Billed <<BASE>>",
            "Statement id <<INVOICE>>",
            "",
            "Prompt-payment allowance <<DISC>>",
            "Late charge <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "Check stock is clipped to this statement.",
            "Date <<DATE>>",
            "Pay to the order of",
            "<<PAYEE>>",
            "Memo <<INVOICE>>",
            "The dollar line is blank.",
            "Clerk <<PREP>> fills the dollar line.",
            "Packet <<BATCH>>",
        ]),
        join([
            "<<CITY>> Treasurer desk",
            "<<ADDR>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "",
            "Owner",
            "<<PAYEE>>",
            "Parcel <<PARCEL>>",
            "Roll <<INVOICE>>",
            "",
            "This tax notice states the figure to pay.",
            "Billed <<BASE>>",
            "Valuation support <<UNITS>>",
            "Early-payment reduction <<DISC>>",
            "Delinquent charge <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "A blank warrant is attached.",
            "Date <<DATE>>",
            "Pay",
            "<<PAYEE>>",
            "Cite <<INVOICE>>",
            "Clerk <<PREP>> enters the net on the warrant.",
            "Packet <<BATCH>>",
        ]),
        join([
            "<<PAYEE>>",
            "<<ADDR>>",
            "<<CITY>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "Account type supplier",
            "Item <<INVOICE>>",
            "",
            "Goods on the weekday delivery",
            "<<ITEM1>> <<LINE1>>",
            "<<ITEM2>> <<LINE2>>",
            "Count <<UNITS>>",
            "Billed <<BASE>>",
            "",
            "Cash discount <<DISC>>",
            "Past-due charge <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "Remittance for the buyer",
            "Date <<DATE>>",
            "Payable to",
            "<<PAYEE>>",
            "Mark <<INVOICE>>",
            "The check amount is blank.",
            "Clerk <<PREP>>",
            "Packet <<BATCH>>",
        ]),
        join([
            "Card bill",
            "<<PAYEE>>",
            "<<ADDR>>",
            "<<CITY>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "Service class water",
            "Reference <<INVOICE>>",
            "",
            "Read the curb box.",
            "Meter prior <<PRIOR>>",
            "Meter present <<CURR>>",
            "Use <<UNITS>>",
            "Use charge <<LINE1>>",
            "Fixed charge <<LINE2>>",
            "Billed <<BASE>>",
            "",
            "On-time allowance <<DISC>>",
            "Finance charge <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "Draw the check on",
            "<<DATE>>",
            "Favor",
            "<<PAYEE>>",
            "Reference <<INVOICE>>",
            "Enter the net. It is not printed.",
            "Clerk <<PREP>>",
            "Packet <<BATCH>>",
        ]),
        join([
            "Improvement district",
            "<<CITY>>",
            "<<ADDR>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "",
            "Charged party",
            "<<PAYEE>>",
            "Bill <<INVOICE>>",
            "Parcel <<PARCEL>>",
            "",
            "Curb work along the frontage.",
            "The hearing set this installment.",
            "Principal <<BASE>>",
            "Stub <<LINE1>>",
            "Remainder <<LINE2>>",
            "",
            "Reduction for prompt payment <<DISC>>",
            "Penalty charge <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "This assessment is the charge on the page.",
            "Check date",
            "<<DATE>>",
            "Payable to",
            "<<PAYEE>>",
            "Memo <<INVOICE>>",
            "Clerk <<PREP>> writes the net.",
            "Packet <<BATCH>>",
        ]),
        join([
            "Purchase desk",
            "<<ADDR>>",
            "<<CITY>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "Order <<INVOICE>>",
            "",
            "Party class vendor",
            "<<PAYEE>>",
            "",
            "Receiving log",
            "<<ITEM1>>",
            "Qty <<UNITS>>",
            "Amount <<LINE1>>",
            "<<ITEM2>>",
            "Amount <<LINE2>>",
            "Billed <<BASE>>",
            "",
            "Trade discount <<DISC>>",
            "Overdue charge <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "Issue the check for the net.",
            "Date <<DATE>>",
            "Order of",
            "<<PAYEE>>",
            "Memo <<INVOICE>>",
            "Clerk <<PREP>>",
            "Packet <<BATCH>>",
        ]),
        join([
            "<<PAYEE>>",
            "<<ADDR>>",
            "<<CITY>>",
            "Account <<ACCT>>",
            "Cycle <<PERIOD>>",
            "",
            "Meter desk note",
            "The route lists this site for gas.",
            "Prior <<PRIOR>>",
            "Present <<CURR>>",
            "Use <<UNITS>>",
            "Commodity <<LINE1>>",
            "Facility <<LINE2>>",
            "Billed <<BASE>>",
            "Statement <<INVOICE>>",
            "",
            "Allowance if current <<DISC>>",
            "Charge after the due date <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "Write the check for the net owed.",
            "Date <<DATE>>",
            "Payable to",
            "<<PAYEE>>",
            "Memo <<INVOICE>>",
            "Clerk <<PREP>>",
            "Packet <<BATCH>>",
        ]),
        join([
            "Fund register",
            "<<CITY>>",
            "<<ADDR>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "Fund label: levy",
            "",
            "The morning tray holds one open row.",
            "Name",
            "<<PAYEE>>",
            "Id <<INVOICE>>",
            "Billed <<BASE>>",
            "Parts <<LINE1>>",
            "Parts <<LINE2>>",
            "Support count <<UNITS>>",
            "Early reduction <<DISC>>",
            "Added rate <<LATE>>",
            "Days past due <<DAYS>>",
            "Check date",
            "<<DATE>>",
            "",
            "Prepare the check for the net.",
            "Clerk <<PREP>>",
            "Packet <<BATCH>>",
        ]),
        join([
            "Remittance half",
            "Attach this half to the check.",
            "Pay",
            "<<PAYEE>>",
            "Date <<DATE>>",
            "Reference <<INVOICE>>",
            "Packet <<BATCH>>",
            "Clerk <<PREP>>",
            "",
            "<<PAYEE>>",
            "<<ADDR>>",
            "<<CITY>>",
            "Account <<ACCT>>",
            "Cycle <<PERIOD>>",
            "",
            "Storeroom tally",
            "<<ITEM1>> <<LINE1>>",
            "<<ITEM2>> <<LINE2>>",
            "Count <<UNITS>>",
            "Billed <<BASE>>",
            "",
            "An invoice for these goods.",
            "On-time deduction <<DISC>>",
            "Past-due addition <<LATE>>",
            "Days past due <<DAYS>>",
            "",
            "Put the net on the check.",
        ]),
        join([
            "Civic plant ledger",
            "Town <<CITY>>",
            "Site <<ADDR>>",
            "Cycle <<PERIOD>>",
            "Account <<ACCT>>",
            "",
            "A utility row from the open batch <<BATCH>>",
            "Date <<DATE>>",
            "Reference <<INVOICE>>",
            "Billed <<BASE>>",
            "Deduction <<DISC>>",
            "Added rate <<LATE>>",
            "Days past due <<DAYS>>",
            "Pay",
            "<<PAYEE>>",
            "",
            "Supporting read prior <<PRIOR>>",
            "Supporting read present <<CURR>>",
            "Use <<UNITS>>",
            "Parts <<LINE1>>",
            "Parts <<LINE2>>",
            "",
            "The dollar line on the check is blank.",
            "Clerk <<PREP>> fills it from this row.",
        ]),
    )


def positive_rate(seed, n):
    return RATES[sha_int(seed, n) % len(RATES)]


def scrub_rates(disc, late):
    halves = (0.5, 1.5, 2.5)
    if disc in halves and late == 5.0:
        late = 3.0
    if late in halves and disc == 5.0:
        disc = 3.0
    return disc, late


def choose_money(seed, i):
    kind = i % 10
    h = sha_int(seed, f"cents-{i}")
    if kind in (1, 5, 7):
        cents = 100000 + (h % 2000000)
    elif kind in (3, 6):
        cents = 50 + (h % 2000)
    elif kind in (2, 8):
        cents = (20 + (h % 400)) * 100
    elif kind == 9:
        cents = 100 + (h % 90000)
        cents = (cents // 10) * 10 + 3
    else:
        cents = 1500 + (h % 250000)
        if kind == 4:
            cents = (cents // 10) * 10 + 7
    return cents


def choose_terms(seed, i):
    kind = i % 10
    if kind == 0:
        days = 0
        disc = positive_rate(seed, f"d-{i}")
        late = 0.0
    elif kind == 1:
        days = 5 + sha_int(seed, f"days-{i}") % 36
        disc = 0.0
        late = positive_rate(seed, f"l-{i}")
    elif kind == 2:
        days = 0
        disc = 0.0
        late = 0.0
    elif kind == 3:
        days = 4 + sha_int(seed, f"days-{i}") % 20
        disc = positive_rate(seed, f"d-{i}")
        late = 0.0
    elif kind == 4:
        days = 0
        disc = positive_rate(seed, f"d-{i}")
        late = positive_rate(seed, f"l-{i}")
    elif kind == 5:
        days = 8 + sha_int(seed, f"days-{i}") % 40
        disc = positive_rate(seed, f"d-{i}")
        late = positive_rate(seed, f"l-{i}")
    elif kind == 6:
        days = 1
        disc = 0.0
        late = positive_rate(seed, f"l-{i}")
    elif kind == 7:
        days = 60 + sha_int(seed, f"days-{i}") % 61
        disc = 0.0
        late = positive_rate(seed, f"l-{i}")
    elif kind == 8:
        days = 0
        disc = 0.0
        late = positive_rate(seed, f"l-{i}")
    else:
        days = 0
        disc = positive_rate(seed, f"d-{i}")
        late = 0.0
    disc, late = scrub_rates(disc, late)
    return days, disc, late


def split_cents(seed, i, total):
    h = sha_int(seed, f"split-{i}")
    if total < 2:
        return total, 0
    lo = max(1, total // 5)
    hi = max(lo, (total * 4) // 5)
    part = lo + (h % (hi - lo + 1))
    if part >= total:
        part = total - 1
    return part, total - part


def fmt_money(cents, style):
    whole, frac = divmod(cents, 100)
    if style in ("comma", "dollarcomma") and whole >= 1000:
        chunks = []
        w = str(whole)
        while w:
            chunks.append(w[-3:])
            w = w[:-3]
        whole_s = ",".join(reversed(chunks))
    else:
        whole_s = str(whole)
    num = whole_s + "." + f"{frac:02d}"
    if style in ("dollar", "dollarcomma"):
        return "$" + num
    return num


def money_number(cents):
    whole, frac = divmod(cents, 100)
    return json.loads(str(whole) + "." + f"{frac:02d}")


def is_whole(rate):
    return abs(rate - round(rate)) < 1e-9


def fmt_percent(rate, words):
    if is_whole(rate):
        num = str(int(round(rate)))
    else:
        num = f"{rate:.1f}"
    if words:
        return num + " percent"
    return num + "%"


def rate_number(rate):
    if is_whole(rate):
        return json.loads(str(int(round(rate))) + ".0")
    return json.loads(f"{rate:.1f}")


def pick_date(seed, i):
    year = 2024 + sha_int(seed, f"date-y-{i}") % 3
    month = 1 + sha_int(seed, f"date-m-{i}") % 12
    day = 1 + sha_int(seed, f"date-d-{i}") % 28
    return datetime.date(year, month, day).isoformat()


def period_for(iso):
    year = int(iso[0:4])
    month = int(iso[5:7])
    if month == 1:
        return "December " + str(year - 1) + " through January " + str(year)
    return (
        MONTHS[month - 2]
        + " "
        + str(year)
        + " through "
        + MONTHS[month - 1]
        + " "
        + str(year)
    )


def two_items(seed, i):
    first = pick(seed, f"item1-{i}", ITEMS)
    second = pick(seed, f"item2-{i}", ITEMS)
    if second == first:
        second = ITEMS[(ITEMS.index(first) + 1) % len(ITEMS)]
    return first, second


def take_payee(seed, i, cat, used):
    pool = PAYEES[cat]
    start = sha_int(seed, f"payee-{i}") % len(pool)
    for step in range(len(pool)):
        name = pool[(start + step) % len(pool)]
        if name not in used[cat]:
            used[cat].append(name)
            return name
    name = pool[start] + " " + batch_name(i)
    used[cat].append(name)
    return name


def make_invoice(seed, i, cat):
    prefix = PREFIXES[cat][i % len(PREFIXES[cat])]
    num = 100000 + sha_int(seed, f"inv-{i}") % 900000
    return prefix + "-" + str(num)


def has_whole(text, phrase):
    start = 0
    n = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        left = i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")
        j = i + n
        right = j == len(text) or not (text[j].isalnum() or text[j] == "_")
        if left and right:
            return True
        start = i + 1


def has_bounded_token(text, token):
    start = 0
    n = len(token)
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        left_ok = i == 0 or not text[i - 1].isdigit()
        j = i + n
        right_ok = j == len(text) or not text[j].isdigit()
        if left_ok and right_ok:
            return True
        start = i + 1


def skeleton(text):
    out = []
    digit = False
    space = False
    for ch in text:
        if ch.isdigit():
            if not digit:
                out.append("0")
                digit = True
            space = False
        else:
            digit = False
            if ch.isspace():
                if not space:
                    out.append(" ")
                    space = True
            else:
                out.append(ch)
                space = False
    return "".join(out).strip()


def check_row(text, facts, cue, cat, tokens):
    if "<<" in text:
        raise RuntimeError("unfilled")
    if tuple(facts.keys()) != FACT_KEYS:
        raise RuntimeError("keys")
    if cue not in CUES[cat]:
        raise RuntimeError("cue")
    if type(facts["days_late"]) is not int:
        raise RuntimeError("days type")
    if type(facts["base_amount"]) is not float:
        raise RuntimeError("base type")
    if type(facts["discount_rate_percent"]) is not float:
        raise RuntimeError("disc type")
    if type(facts["late_fee_percent"]) is not float:
        raise RuntimeError("late type")
    for key in ("payee", "invoice_number", "check_date"):
        if facts[key].strip() == "":
            raise RuntimeError("empty")
        if not has_whole(text, facts[key]):
            raise RuntimeError("missing " + key)
    if not has_whole(text, cue):
        raise RuntimeError("missing cue")
    low = text.lower()
    for other, words in CUES.items():
        if other == cat:
            continue
        for word in words:
            if has_whole(low, word):
                raise RuntimeError("foreign " + word)
    if not has_bounded_token(text, tokens["BASE"]):
        raise RuntimeError("base")
    if not has_bounded_token(text, tokens["DISC"]):
        raise RuntimeError("disc")
    if not has_bounded_token(text, tokens["LATE"]):
        raise RuntimeError("late")
    if not has_bounded_token(text, tokens["DAYS"]):
        raise RuntimeError("days")


def make_row(seed, i, cue, cat, used, forms):
    days, disc, late = choose_terms(seed, i)
    cents = choose_money(seed, i)
    style = MONEY_STYLES[i % len(MONEY_STYLES)]
    words = i % 2 == 1
    line1, line2 = split_cents(seed, i, cents)
    payee = take_payee(seed, i, cat, used)
    invoice = make_invoice(seed, i, cat)
    iso = pick_date(seed, i)
    item1, item2 = two_items(seed, i)
    street_no = 100 + sha_int(seed, f"addr-{i}") % 9900
    addr = str(street_no) + " " + pick(seed, f"street-{i}", STREETS)
    city = pick(seed, f"city-{i}", CITIES)
    prep = pick(seed, f"prep-{i}", PREPS)
    acct = "K" + str(100000 + sha_int(seed, f"acct-{i}") % 900000)
    prior = 1000 + sha_int(seed, f"prior-{i}") % 90000
    units = 10 + sha_int(seed, f"units-{i}") % 4000
    curr = prior + units
    lot = 1 + sha_int(seed, f"parcel-a-{i}") % 200
    block = 1 + sha_int(seed, f"parcel-b-{i}") % 40
    parcel = "Lot " + str(lot) + " Block " + str(block)
    base_s = fmt_money(cents, style)
    mapping = {
        "PAYEE": payee,
        "ADDR": addr,
        "CITY": city,
        "PERIOD": period_for(iso),
        "ACCT": acct,
        "PRIOR": str(prior),
        "CURR": str(curr),
        "UNITS": str(units),
        "LINE1": fmt_money(line1, style),
        "LINE2": fmt_money(line2, style),
        "BASE": base_s,
        "INVOICE": invoice,
        "DISC": fmt_percent(disc, words),
        "LATE": fmt_percent(late, words),
        "DAYS": str(days),
        "DATE": iso,
        "PREP": prep,
        "BATCH": batch_name(i),
        "PARCEL": parcel,
        "ITEM1": item1,
        "ITEM2": item2,
    }
    text = forms[i % len(forms)]
    for key, val in mapping.items():
        text = text.replace("<<" + key + ">>", val)
    facts = {
        "payee": payee,
        "payment_category": cat,
        "invoice_number": invoice,
        "base_amount": money_number(cents),
        "discount_rate_percent": rate_number(disc),
        "late_fee_percent": rate_number(late),
        "days_late": days,
        "check_date": iso,
    }
    tokens = {
        "BASE": base_s,
        "DISC": mapping["DISC"],
        "LATE": mapping["LATE"],
        "DAYS": mapping["DAYS"],
    }
    return facts, text, tokens


def build(seed, count):
    forms = templates()
    if len(forms) != len(SPECS):
        raise RuntimeError("forms")
    used = {"utility": [], "tax": [], "vendor": []}
    rows = []
    folded = []
    skeletons = []
    for i in range(count):
        cue, cat = SPECS[i % len(SPECS)]
        facts, text, tokens = make_row(seed, i, cue, cat, used, forms)
        check_row(text, facts, cue, cat, tokens)
        key = " ".join(text.lower().split())
        if key in folded:
            raise RuntimeError("duplicate input")
        folded.append(key)
        skeletons.append(skeleton(text))
        rows.append(
            {
                "id": f"v-1059-{i:02d}",
                "sample_no": SAMPLE_NO,
                "input": text,
                "facts": facts,
            }
        )
    if count >= 2:
        seen = []
        for skel in skeletons:
            if skel in seen:
                continue
            seen.append(skel)
            c = 0
            for item in skeletons:
                if item == skel:
                    c = c + 1
            if c * 2 > count:
                raise RuntimeError("wording")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        raise RuntimeError("per-task")
    rows = build(args.seed, args.per_task)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
