#!/usr/bin/env python3
"""Blind validation cases for sample 1059, payment checks."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1059

REQUIRED = [
    "payee",
    "usage_units",
    "rate_per_unit",
    "fixed_charge",
    "tax_rate_percent",
    "due_date",
    "memo_label",
]

USAGE_POOLS = {
    "normal": [120, 240, 360, 480, 640, 860, 980, 1100, 1240, 1560, 2100, 3480],
    "small": [16, 27, 32, 45, 51],
    "fraction": [88.5, 120.5, 240.25, 560.5, 980.5],
    "large": [10240, 12840, 15600, 18420, 21350],
}

RATE_POOLS = {
    "rate": [0.11, 0.25, 0.45, 0.65, 0.85, 1.15, 1.35, 1.8, 2.25, 2.4],
    "whole": [36, 42, 48, 55, 63],
    "parts": [2.75, 3.25, 4.5, 5.25],
    "small": [0.04, 0.05, 0.08, 0.09],
}

FIXED_POOLS = {
    "fixed": [6.5, 9.5, 12.5, 17.5, 22.5, 27.5, 33.5, 40.5],
    "credit": [-4.5, -8.5, -12.5, -16.5],
}

TAX_POOLS = {
    "tax": [1.5, 2.5, 3.5, 4.0, 5.5, 6.0, 6.5, 7.5, 9.5],
    "fine": [6.75, 7.25, 8.25, 8.5],
}

PERIODS = [
    ("2025-10-01", "2025-10-31"),
    ("2025-11-01", "2025-11-30"),
    ("2025-12-01", "2025-12-31"),
    ("2026-01-01", "2026-01-31"),
    ("2026-02-01", "2026-02-28"),
]

ROUTES = [
    "willow", "maple", "birch", "alder", "holly",
    "rowan", "aspen", "linden", "poplar", "spruce",
    "hazel", "yarrow", "thyme", "sorrel", "balsam",
    "fennel", "lupine", "myrtle", "laurel", "sorrel",
]

CASES = [
    {
        "builder": "water",
        "payee": "Harbor Supply Co",
        "memo": "Acct 4471 water",
        "street": "Canal Street, Bay Ward",
        "due": "2026-03-14",
        "usage_mode": "normal",
        "rate_mode": "rate",
        "fixed_mode": "fixed",
        "tax_mode": "tax",
        "tax_style": "mark",
        "money_style": "dollar",
        "fixed_style": "dollar",
    },
    {
        "builder": "electric",
        "payee": "Cedar Grid Utility",
        "memo": "Meter 88 electric",
        "street": "Lamp Avenue, Cedar Town",
        "due": "2026-04-02",
        "usage_mode": "normal",
        "rate_mode": "rate",
        "fixed_mode": "zero",
        "tax_mode": "tax",
        "tax_style": "mark",
        "money_style": "dollar",
        "fixed_style": "dollar",
    },
    {
        "builder": "taxwarrant",
        "payee": "Field County Treasurer",
        "memo": "Parcel 2201 levy",
        "street": "Mill Road, Field County",
        "due": "2026-05-18",
        "usage_mode": "normal",
        "rate_mode": "rate",
        "fixed_mode": "fixed",
        "tax_mode": "tax",
        "tax_style": "word",
        "money_style": "dollar",
        "fixed_style": "dollar",
    },
    {
        "builder": "haul",
        "payee": "Lumen Waste Co",
        "memo": "Route 14 haul",
        "street": "Dock Lane, Lumen Yard",
        "due": "2026-06-09",
        "usage_mode": "small",
        "rate_mode": "whole",
        "fixed_mode": "fixed",
        "tax_mode": "zero",
        "tax_style": "mark",
        "money_style": "dollars",
        "fixed_style": "dollars",
    },
    {
        "builder": "parts",
        "payee": "Red Barn Parts Co",
        "memo": "Shop air 2",
        "street": "Barn Way, Red Hill",
        "due": "2026-07-21",
        "usage_mode": "normal",
        "rate_mode": "parts",
        "fixed_mode": "fixed",
        "tax_mode": "fine",
        "tax_style": "word",
        "money_style": "dollars",
        "fixed_style": "dollars",
    },
    {
        "builder": "copier",
        "payee": "Copyroom Services Co",
        "memo": "Click acct 303",
        "street": "Oak Hall, Copy Plaza",
        "due": "2026-08-11",
        "usage_mode": "zero",
        "rate_mode": "small",
        "fixed_mode": "fixed",
        "tax_mode": "tax",
        "tax_style": "mark",
        "money_style": "dollar",
        "fixed_style": "dollar",
    },
    {
        "builder": "gas",
        "payee": "Saltmarsh Gas Utility",
        "memo": "Plant bay gas",
        "street": "Stack Road, Saltmarsh",
        "due": "2026-09-30",
        "usage_mode": "fraction",
        "rate_mode": "rate",
        "fixed_mode": "fixed",
        "tax_mode": "tax",
        "tax_style": "word",
        "money_style": "dollar",
        "fixed_style": "dollar",
    },
    {
        "builder": "sewer",
        "payee": "Pike Sewer Utility",
        "memo": "Lot 19 sewer",
        "street": "Tide Street, Pike Landing",
        "due": "2026-10-15",
        "usage_mode": "large",
        "rate_mode": "rate",
        "fixed_mode": "fixed",
        "tax_mode": "tax",
        "tax_style": "mark",
        "money_style": "dollar",
        "fixed_style": "dollar",
    },
    {
        "builder": "excise",
        "payee": "State Excise Desk",
        "memo": "Excise file 77",
        "street": "Capitol Annex, State House",
        "due": "2028-02-29",
        "usage_mode": "normal",
        "rate_mode": "rate",
        "fixed_mode": "fixed",
        "tax_mode": "tax",
        "tax_style": "mark",
        "money_style": "dollar",
        "fixed_style": "dollar",
    },
    {
        "builder": "irrig",
        "payee": "Vale Irrigation Co",
        "memo": "Ditch 4 water",
        "street": "Flume Road, Vale Flats",
        "due": "2026-12-08",
        "usage_mode": "normal",
        "rate_mode": "rate",
        "fixed_mode": "credit",
        "tax_mode": "tax",
        "tax_style": "word",
        "money_style": "plain",
        "fixed_style": "plain",
    },
]


def draw(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def between(seed, n, lo, hi):
    span = hi - lo + 1
    return lo + (int.from_bytes(draw(seed, n)[:8], "big") % span)


def canon(value):
    return json.dumps(value)


def pick_other(seed, n, seq, banned):
    start = int.from_bytes(draw(seed, n)[:8], "big") % len(seq)
    for step in range(len(seq)):
        choice = seq[(start + step) % len(seq)]
        if canon(choice) not in banned:
            return choice
    return seq[start]


def choose_number(seed, n, mode, pools, zero_value, banned):
    if mode == "zero":
        return zero_value
    return pick_other(seed, n, pools[mode], banned)


def dodge(seed, n, lo, hi, banned):
    value = between(seed, n, lo, hi)
    step = 0
    while canon(value) in banned and step < 50:
        value += 1
        if value > hi:
            value = lo
        step += 1
    return value


def lines(rows):
    return "\n".join(rows)


def word_char(ch):
    return ch.isalnum() or ch == "_"


def phrase_stated(text, phrase):
    if phrase is None or phrase == "" or phrase.strip() == "":
        return False
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else " "
        after_at = found + len(phrase)
        after = text[after_at] if after_at < len(text) else " "
        if not word_char(before) and not word_char(after):
            return True
        start = found + 1


def money(value, style):
    token = canon(value)
    if style == "dollar":
        if token.startswith("-"):
            return token
        return "$" + token
    if style == "dollars":
        return token + " dollars"
    if style == "plain":
        return token
    raise ValueError(style)


def tax_text(value, style):
    token = canon(value)
    if style == "word":
        return token + " percent"
    if style == "mark":
        return token + "%"
    raise ValueError(style)


def route_name(index):
    if index < len(ROUTES):
        return ROUTES[index]
    return ROUTES[index % len(ROUTES)] + " " + ROUTES[(index // len(ROUTES)) % len(ROUTES)]


def reserved_tokens(text):
    found = set()
    current = ""
    for ch in text:
        if ch.isdigit():
            current += ch
        else:
            if current:
                found.add(current)
                found.add(str(int(current)))
                found.add(canon(int(current)))
            current = ""
    if current:
        found.add(current)
        found.add(str(int(current)))
        found.add(canon(int(current)))
    return found


def render_water(p):
    return lines([
        "HARBOR MUNICIPAL WATER",
        "Accounts payable packet",
        "Water utility bill",
        f"Batch name: {p['route']}",
        "Public Works desk",
        f"Service address: {p['street']}",
        f"Billing period: {p['pstart']} to {p['pend']}",
        f"Invoice: HV-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "The city meter crew read the plant well. Pay this water utility by check.",
        "Do not set up a wire. Leave the amount line blank until the charges are calculated.",
        "",
        f"Vendor: {p['payee']}",
        f"Flat service fee: {p['fixed']}",
        f"Volume billed: {p['usage']} CCF",
        f"Price for each CCF: {p['rate']}",
        f"Municipal tax: {p['tax']}",
        f"Pay by: {p['due']}",
        f"Check memo must read: {p['memo']}",
        "",
        f"Start read: {p['open']}",
        f"End read: {p['close']}",
        f"Prior balance already paid on the last check: {p['decoy']}",
        "",
        "Calculate the current charges and prepare the check for this water utility.",
    ])


def render_electric(p):
    return lines([
        "CEDAR SUBSTATION",
        "Electric utility bill",
        f"Batch name: {p['route']}",
        "Facilities desk",
        f"Service address: {p['street']}",
        f"Meter period: {p['pstart']} through {p['pend']}",
        f"Account: EL-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "Outage credit was posted last month and is not repeated here.",
        "Paper check only. Do not fill the amount until the tariff lines are calculated.",
        "",
        f"Due date: {p['due']}",
        f"Memo line: {p['memo']}",
        f"Tariff tax: {p['tax']}",
        f"Kilowatt-hours: {p['usage']}",
        f"Energy price per kilowatt-hour: {p['rate']}",
        f"Facilities charge: {p['fixed']}",
        f"Remit the check to: {p['payee']}",
        "",
        f"Start read: {p['open']}",
        f"End read: {p['close']}",
        f"Deposit on file, not part of this bill: {p['decoy']}",
        "",
        "Calculate the current charges and prepare the check for this electric utility.",
    ])


def render_taxwarrant(p):
    return lines([
        "FIELD COUNTY TAX OFFICE",
        "Tax warrant for a special assessment",
        f"Batch name: {p['route']}",
        "Treasurer desk",
        f"Situs: {p['street']}",
        f"Valuation window: {p['pstart']} - {p['pend']}",
        f"Warrant: TX-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "The board adopted this special assessment in open session.",
        "This is a tax payment, not a utility bill. The treasurer accepts a check.",
        "The warrant amount is not printed.",
        "",
        f"Payable to: {p['payee']}",
        f"Last day a check will be accepted: {p['due']}",
        f"Assessment memo: {p['memo']}",
        f"Levy rate: {p['tax']}",
        f"Assessed units: {p['usage']}",
        f"Dollars charged per unit: {p['rate']}",
        f"Flat filing levy: {p['fixed']}",
        "",
        f"Suspense item on a different docket: {p['decoy']}",
        "",
        "Calculate the amount due and prepare the check for this tax.",
    ])


def render_haul(p):
    return lines([
        "YARD OPERATIONS",
        "Hauling ticket",
        f"Batch name: {p['route']}",
        "Other payment for waste hauling. Not a utility account and not a tax bill.",
        f"Site: {p['street']}",
        f"Service window: {p['pstart']} to {p['pend']}",
        f"Ticket: HL-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "The extra Saturday pull was cancelled and is not on this ticket.",
        "Issue a check to the carrier.",
        "",
        f"Reference memo: {p['memo']}",
        f"Pull count: {p['usage']}",
        f"Charge per pull: {p['rate']}",
        f"Monthly box rental: {p['fixed']}",
        f"Tax on this invoice: {p['tax']}",
        f"Carrier: {p['payee']}",
        f"Due date for the check: {p['due']}",
        "",
        f"Credit already applied on a prior check: {p['decoy']}",
        "",
        "Calculate the open ticket and prepare the check for this other payment.",
    ])


def render_parts(p):
    return lines([
        "MAINTENANCE SHOP",
        "Parts statement",
        f"Batch name: {p['route']}",
        "Other payment for shop parts. Not a utility bill and not a tax.",
        f"Ship-to: {p['street']}",
        f"Coverage: {p['pstart']} through {p['pend']}",
        f"Statement: PB-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "The gasket shipment was short and is not billed here. The shop pays this by check.",
        "",
        f"Unit price: {p['rate']}",
        f"Units drawn: {p['usage']}",
        f"Restocking fee: {p['fixed']}",
        f"Sales tax: {p['tax']}",
        f"From: {p['payee']}",
        f"Due date: {p['due']}",
        f"Memo line: {p['memo']}",
        "",
        f"Catalog deposit, billed on a different invoice: {p['decoy']}",
        "",
        "Calculate the statement and prepare the check for this other payment.",
    ])


def render_copier(p):
    return lines([
        "ADMIN FLOOR",
        "Click statement",
        f"Batch name: {p['route']}",
        "Other payment for copier service. Not a utility bill and not a tax.",
        f"Machine room: {p['street']}",
        f"Term: {p['pstart']} to {p['pend']}",
        f"Contract: CP-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "Color clicks are on a separate contract and are not listed here.",
        "Accounts payable will cut a check. Clicks this cycle may be zero.",
        "",
        f"Tax rate: {p['tax']}",
        f"Base rental: {p['fixed']}",
        f"Each click costs: {p['rate']}",
        f"Clicks billed: {p['usage']}",
        f"Memo they want printed: {p['memo']}",
        f"Pay by: {p['due']}",
        f"Remit to: {p['payee']}",
        "",
        f"Supplies estimate, not on this statement: {p['decoy']}",
        "",
        "Calculate what is owed and prepare the check for this other payment.",
    ])


def render_gas(p):
    return lines([
        "BOILER HOUSE",
        "Gas utility bill",
        f"Batch name: {p['route']}",
        f"Plant address: {p['street']}",
        f"Flow period: {p['pstart']} - {p['pend']}",
        f"Bill: GS-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "The interruptible rider does not apply to this plant. The gas account is paid by check.",
        "",
        f"Supplier: {p['payee']}",
        f"Therms: {p['usage']}",
        f"Due date on the bill: {p['due']}",
        f"Per-therm rate: {p['rate']}",
        f"Print this memo: {p['memo']}",
        f"Pipeline demand charge: {p['fixed']}",
        f"Utility tax: {p['tax']}",
        "",
        f"Forecast for next month, not due now: {p['decoy']}",
        "",
        "Calculate the schedule and prepare the check for this gas utility.",
    ])


def render_sewer(p):
    return lines([
        "TREATMENT PLANT",
        "Sewer utility billing card",
        f"Batch name: {p['route']}",
        f"Premises: {p['street']}",
        f"From {p['pstart']} to {p['pend']}",
        f"Bill id: SW-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "Stormwater is billed by a different office and is not on this card.",
        "Sewer charges are paid by check.",
        "",
        f"Dollars per unit: {p['rate']}",
        f"Volume in units: {p['usage']}",
        f"Fixed service: {p['fixed']}",
        f"Account memo: {p['memo']}",
        f"Tax: {p['tax']}",
        f"Bill from: {p['payee']}",
        f"Pay by: {p['due']}",
        "",
        f"Start read: {p['open']}",
        f"End read: {p['close']}",
        f"Permit deposit, leave it on the permit: {p['decoy']}",
        "",
        "Calculate the amount on this card and prepare the check for this sewer utility.",
    ])


def render_excise(p):
    return lines([
        "COMPLIANCE OFFICE",
        "Excise tax payment slip",
        f"Batch name: {p['route']}",
        f"Office: {p['street']}",
        f"Period covered: {p['pstart']} to {p['pend']}",
        f"Slip: EX-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "The estimated payment was withdrawn and is not due.",
        "This payment is a tax, not a utility bill. Excise is paid by check.",
        "",
        f"Filing fee: {p['fixed']}",
        f"Tax rate: {p['tax']}",
        f"Units subject to excise: {p['usage']}",
        f"Rate for each unit: {p['rate']}",
        f"Statutory due date: {p['due']}",
        f"Agency: {p['payee']}",
        f"Memo: {p['memo']}",
        "",
        f"Withdrawn estimate, ignore: {p['decoy']}",
        "",
        "Calculate Schedule A and prepare the check for this tax.",
    ])


def render_irrig(p):
    return lines([
        "GROUNDS OFFICE",
        "Purchasing register excerpt",
        f"Batch name: {p['route']}",
        "Other payment for irrigation turns. Outside the utility roster and not a tax levy.",
        f"Yard: {p['street']}",
        f"Window: {p['pstart']} to {p['pend']}",
        f"Register: IR-{p['inv']}",
        f"Work order: WO-{p['wo']}",
        f"Clerk line: {p['phone']}",
        "",
        "The ditch rider filed this turn sheet. The cooperative is paid by check.",
        "A negative flat fee is a credit. The freight row was already paid.",
        "",
        "Vendor | Due | Memo | Turns | Dollars per turn | Flat fee | District tax",
        "PAID North Freight Co | 2026-01-04 | Closed freight | 12 | 9 | 3 | 1.0%",
        "OPEN " + p["payee"] + " | " + p["due"] + " | " + p["memo"] + " | " + p["usage"] + " | " + p["rate"] + " | " + p["fixed"] + " | " + p["tax"],
        "",
        f"Budget encumbrance, not the check amount: {p['decoy']}",
        "",
        "Calculate the open row and prepare the check for this other payment.",
    ])


RENDER = {
    "water": render_water,
    "electric": render_electric,
    "taxwarrant": render_taxwarrant,
    "haul": render_haul,
    "parts": render_parts,
    "copier": render_copier,
    "gas": render_gas,
    "sewer": render_sewer,
    "excise": render_excise,
    "irrig": render_irrig,
}


def build_one(seed, index):
    case = CASES[index % len(CASES)]
    base = (index + 1) * 100
    banned = reserved_tokens(case["memo"] + " " + case["due"])
    usage = choose_number(seed, base + 1, case["usage_mode"], USAGE_POOLS, 0, set(banned))
    banned.add(canon(usage))
    rate = choose_number(seed, base + 2, case["rate_mode"], RATE_POOLS, 0, set(banned))
    banned.add(canon(rate))
    fixed = choose_number(seed, base + 3, case["fixed_mode"], FIXED_POOLS, 0, set(banned))
    banned.add(canon(fixed))
    tax = choose_number(seed, base + 4, case["tax_mode"], TAX_POOLS, 0.0, set(banned))
    fact_canons = {canon(usage), canon(rate), canon(fixed), canon(tax)}
    if case["builder"] in ("water", "electric", "sewer"):
        open_read = dodge(seed, base + 12, 5000, 9000, fact_canons)
        close_read = open_read + usage
    else:
        open_read = None
        close_read = None
    distractor_ban = set(fact_canons)
    if open_read is not None:
        distractor_ban.add(canon(open_read))
        distractor_ban.add(canon(close_read))
    decoy = dodge(seed, base + 6, 400, 7500, distractor_ban)
    inv = dodge(seed, base + 7, 10000, 99999, fact_canons)
    street_no = dodge(seed, base + 8, 100, 999, fact_canons)
    wo = dodge(seed, base + 11, 100, 999, fact_canons)
    phone_n = dodge(seed, base + 10, 2000, 8999, fact_canons)
    period = PERIODS[int.from_bytes(draw(seed, base + 9)[:8], "big") % len(PERIODS)]
    facts = {
        "payee": case["payee"],
        "usage_units": usage,
        "rate_per_unit": rate,
        "fixed_charge": fixed,
        "tax_rate_percent": tax,
        "due_date": case["due"],
        "memo_label": case["memo"],
    }
    packed = {
        "payee": case["payee"],
        "memo": case["memo"],
        "due": case["due"],
        "usage": canon(usage),
        "rate": money(rate, case["money_style"]),
        "fixed": money(fixed, case["fixed_style"]),
        "tax": tax_text(tax, case["tax_style"]),
        "street": canon(street_no) + " " + case["street"],
        "pstart": period[0],
        "pend": period[1],
        "inv": canon(inv),
        "phone": "555-" + canon(phone_n),
        "wo": canon(wo),
        "decoy": money(decoy, "dollar"),
        "open": canon(open_read) if open_read is not None else "",
        "close": canon(close_read) if close_read is not None else "",
        "route": route_name(index),
    }
    text = RENDER[case["builder"]](packed)
    row = {
        "id": "v-1059-" + format(index, "02d"),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }
    return row


def id_ok(value):
    if not isinstance(value, str) or not value.startswith("v-"):
        return False
    rest = value[2:]
    if len(rest) < 1 or len(rest) > 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def fold_wording(text):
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


def validate_row(row):
    if list(row.keys()) != ["id", "sample_no", "input", "facts"]:
        raise RuntimeError("row keys")
    if row["sample_no"] != SAMPLE_NO:
        raise RuntimeError("sample")
    if not id_ok(row["id"]):
        raise RuntimeError("id")
    facts = row["facts"]
    if list(facts.keys()) != REQUIRED:
        raise RuntimeError("fact keys")
    text = row["input"]
    if not isinstance(text, str) or text.strip() == "":
        raise RuntimeError("input")
    for key in ("payee", "due_date", "memo_label"):
        value = facts[key]
        if not isinstance(value, str) or value.strip() == "":
            raise RuntimeError(key)
        if not phrase_stated(text, value):
            raise RuntimeError("unstated " + key)
    for key in ("usage_units", "rate_per_unit", "fixed_charge", "tax_rate_percent"):
        value = facts[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RuntimeError(key)
    for key in ("usage_units", "rate_per_unit", "fixed_charge"):
        if not phrase_stated(text, canon(facts[key])):
            raise RuntimeError("unstated " + key)
    tax = canon(facts["tax_rate_percent"])
    if (tax + "%") not in text and (tax + " percent") not in text:
        raise RuntimeError("unstated tax")


def validate_batch(rows):
    ids = []
    texts = []
    for row in rows:
        validate_row(row)
        ids.append(row["id"])
        texts.append(row["input"])
    if len(set(ids)) != len(ids):
        raise RuntimeError("duplicate id")
    identities = [" ".join(text.lower().split()) for text in texts]
    if len(set(identities)) != len(identities):
        raise RuntimeError("duplicate input")
    if len(texts) >= 2:
        counts = {}
        for text in texts:
            key = fold_wording(text)
            counts[key] = counts.get(key, 0) + 1
        if max(counts.values()) > len(texts) / 2.0:
            raise RuntimeError("wording variety")


def build(seed, count):
    return [build_one(seed, index) for index in range(count)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    rows = build(args.seed, args.per_task)
    validate_batch(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
