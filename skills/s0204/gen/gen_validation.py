import argparse
import hashlib
import json

SAMPLE_NO = 204
TASK_TAG = "t20473"

ROTATION = [
    ("residential", "residential"),
    ("commercial", "commercial"),
    ("industrial", "industrial"),
    ("residential", "single-family"),
    ("commercial", "retail"),
    ("industrial", "manufacturing"),
    ("residential", "home"),
    ("commercial", "office"),
    ("industrial", "plant"),
]

ALL_CUES = [
    "residential",
    "single-family",
    "home",
    "commercial",
    "retail",
    "office",
    "industrial",
    "manufacturing",
    "plant",
]

NAMES = {
    "residential": [
        "Mara Ellison",
        "Jonas Adler",
        "Priya Shah",
        "Evan Brooks",
        "Helen Cho",
        "Ruth Padilla",
        "Omar Farid",
        "Celia Nguyen",
    ],
    "commercial": [
        "Marlin Supply Co",
        "Linden Bakery",
        "Brightline Goods",
        "Westfork Outfitters",
        "Cedar Counter Deli",
        "Northstar Books",
        "Yellow Lantern Cafe",
        "Pebble Row Tailors",
    ],
    "industrial": [
        "Red Clay Foundry",
        "Summit Alloys",
        "Kestrel Machining",
        "Ironwood Fabrication",
        "Blue Kiln Ceramics",
        "Harrow Steel Forming",
        "Quarry Line Castings",
        "Dover Gear Cutting",
    ],
}

CITIES = [
    "Millford",
    "Bracken",
    "Osterville",
    "Redhook",
    "Pinehaven",
    "Caldera",
    "Westdale",
    "Kittredge",
]
MONTHS = [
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
]
TAGS = [
    "Bramble",
    "Quarry",
    "Lantern",
    "Meadow",
    "Cinder",
    "Osprey",
    "Thistle",
    "Granite",
    "Willow",
    "Badger",
    "Hemlock",
    "Sparrow",
]
BASINS = [
    "North Basin",
    "East Basin",
    "West Basin",
    "South Basin",
    "Hill Basin",
    "Creek Basin",
]
STREETS = [
    "Maple Street",
    "Cedar Avenue",
    "Willow Road",
    "Quarry Road",
    "Lantern Way",
    "Meadow Lane",
    "Cinder Path",
    "Osprey Court",
]
PREFIXES = ["SW", "SS", "WW", "SC", "UT", "SD"]


def digest_int(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), "big")


def alpha_mark(i):
    i += 1
    chars = []
    while i:
        i, r = divmod(i - 1, 26)
        chars.append(chr(ord("A") + r))
    return "".join(reversed(chars))


def fmt_money_body(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    whole, frac = divmod(cents, 100)
    return f"{sign}{whole}.{frac:02d}"


def as_float(cents):
    if cents == 0:
        return 0.0
    return float(fmt_money_body(cents))


def show_money(cents, style):
    body = fmt_money_body(cents)
    if cents < 0:
        return body
    if style % 2 == 0:
        return f"${body}"
    return f"{body} dollars"


def nudge(cents, banned):
    step = 137 if cents > 0 else -137
    guard = 0
    while guard < 30 and (abs(cents) // 100 in banned):
        cents += step
        guard += 1
    return cents


def word_blob(text):
    chars = []
    for ch in text:
        if ch.isalnum() or ch == "-" or ch.isspace():
            chars.append(ch.lower())
        else:
            chars.append(" ")
    return " ".join("".join(chars).split())


def has_phrase(text, phrase):
    blob = word_blob(text)
    return f" {phrase.lower()} " in f" {blob} "


def present_token(text, token, integer):
    start = 0
    n = len(token)
    while True:
        j = text.find(token, start)
        if j < 0:
            return False
        before = text[j - 1] if j > 0 else " "
        end = j + n
        after = text[end] if end < len(text) else " "
        bad_before = before.isdigit() or before == "." or (integer and before == "-")
        nxt_digit = end + 1 < len(text) and text[end + 1].isdigit()
        bad_after = after.isdigit() or (integer and after == "." and nxt_digit)
        if not bad_before and not bad_after:
            return True
        start = j + 1


def wording_key(text):
    chars = []
    prev_digit = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                chars.append("0")
            prev_digit = True
        else:
            chars.append(ch)
            prev_digit = False
    return " ".join("".join(chars).split())


def doc_packet(c):
    return "\n".join([
        f"{c['city']} Wastewater Records",
        "Environmental compliance billing packet",
        f"Cycle {c['month']} {c['year']}",
        f"Packet mark {c['mark']}",
        f"Binder {c['tag']}",
        f"Basin {c['basin']}",
        "",
        "Packet of data to calculate sewer service charges and capacity fees.",
        "Prepare the determinants from the slips and leave every extension blank.",
        "Inspection sampling stays in a separate folder.",
        "",
        "Class slip",
        f"Class of service entered as {c['cue']}.",
        f"Service address {c['street']}, {c['city']}.",
        "",
        "Name slip",
        f"Customer {c['customer_name']}",
        "",
        "Account slip",
        f"Account {c['account_id']}",
        "",
        "Ledger slip",
        f"Unpaid prior balance brought forward: {c['bal']}.",
        "",
        "Capacity slip",
        f"Equivalent capacity units assigned: {c['units']}.",
        f"The capacity fee is {c['fee']} per unit.",
        "",
        "Ordinance slip",
        f"The sewer service rate is {c['rate']} per 1000 gallons.",
        "",
        "Meter slip",
        f"Consumption accepted for the sewer service charge is {c['gal']} gallons.",
    ])


def doc_memo(c):
    return "\n".join([
        "Memorandum",
        "Environmental compliance desk",
        f"To the {c['city']} sewer billing desk",
        f"Subject {c['month']} {c['year']} determinants",
        f"Packet mark {c['mark']}",
        f"Folder {c['tag']}",
        f"Basin {c['basin']}",
        "",
        "Desk file of data to calculate sewer service charges and capacity fees.",
        "Prepare these workpapers and do not extend the charges on this copy.",
        "The meter book, the rate ordinance, and the engineering card were pulled this morning.",
        "",
        "Ledger",
        f"The treasurer lists the unpaid prior balance as {c['bal']}.",
        "",
        "Who is billed",
        f"The application lists class {c['cue']}.",
        f"Bill account {c['account_id']} for {c['customer_name']}.",
        f"Premises sit on {c['street']}.",
        "",
        "Capacity fees backup",
        f"Engineering assigned {c['units']} equivalent capacity units.",
        f"Adopted fee per unit {c['fee']}.",
        "",
        "Sewer service charges backup",
        f"Rate book entry {c['rate']} per 1000 gallons.",
        f"Metered gallons to apply: {c['gal']} gallons.",
    ])


def doc_register(c):
    return "\n".join([
        f"{c['city']} sewer account register",
        "Environmental compliance register",
        f"Period {c['month']} {c['year']}",
        f"Packet mark {c['mark']}",
        f"Volume {c['tag']}",
        f"Basin {c['basin']}",
        "",
        "Register of data to calculate sewer service charges and capacity fees.",
        "Prepare one source row. The charge columns are intentionally empty.",
        "Gallons come from the meter book. The rate comes from the sewer ordinance. Units and the unit fee come from the capacity card. The balance comes from collections.",
        "",
        "Row fields in order: unpaid prior balance, class wording, customer, account, equivalent capacity units, capacity fee per unit, gallons billed, sewer rate per 1000 gallons.",
        f"{c['bal']} | {c['cue']} | {c['customer_name']} | {c['account_id']} | {c['units']} units | {c['fee']} per unit | {c['gal']} gallons | {c['rate']} per 1000 gallons",
        "",
        f"The premises are on {c['street']}.",
    ])


def doc_ordinance(c):
    return "\n".join([
        f"Ordinance excerpt, {c['city']} sewer utility",
        "Environmental compliance ordinance backup",
        f"Effective for {c['month']} {c['year']}",
        f"Packet mark {c['mark']}",
        f"Docket {c['tag']}",
        f"Basin {c['basin']}",
        "",
        "Ordinance backup with data to calculate sewer service charges and capacity fees.",
        "Prepare the account schedule from the sections below. Do not extend the charges here.",
        "The adopted pages were copied by the compliance clerk and stapled to the account schedule.",
        "",
        "Section on sewer service charges",
        f"Commodity rate {c['rate']} per 1000 gallons of metered use.",
        "",
        "Section on capacity fees",
        f"Fee per equivalent capacity unit {c['fee']}.",
        f"Units assigned to the account: {c['units']}.",
        "",
        "Account schedule attached to the ordinance copy",
        f"Service class box reads {c['cue']}.",
        f"Account {c['account_id']}",
        f"Customer {c['customer_name']}",
        f"Street {c['street']}",
        f"Metered use this cycle {c['gal']} gallons.",
        f"Unpaid prior balance {c['bal']}.",
    ])


def doc_notebook(c):
    return "\n".join([
        "Environmental compliance notebook",
        f"{c['city']} collection basin {c['basin']}",
        f"{c['month']} {c['year']}",
        f"Packet mark {c['mark']}",
        f"Entry {c['tag']}",
        "",
        "Notebook of data to calculate sewer service charges and capacity fees.",
        "Prepare the figures from the card, the ordinance, the route sheet, and collections.",
        "Walked the meter setting and compared the route sheet with the engineering card.",
        "No adjustment ticket was attached. Sampling notes stay in the inspection folder and are not part of this billing extract.",
        "",
        f"I confirmed {c['units']} equivalent capacity units on the engineering card, with the capacity fee at {c['fee']} per unit.",
        f"The rate ordinance lists {c['rate']} per 1000 gallons for the sewer service charge.",
        f"The route sheet shows {c['gal']} gallons billed at {c['street']}.",
        f"Collections still shows an unpaid prior balance of {c['bal']}.",
        f"The account is {c['account_id']} and the customer is {c['customer_name']}.",
        f"The inspection sheet shows {c['cue']} in the class blank.",
    ])


def doc_schedule(c):
    return "\n".join([
        f"{c['city']} utility billing schedule",
        "Environmental compliance schedule",
        f"Service month {c['month']} {c['year']}",
        f"Packet mark {c['mark']}",
        f"Schedule {c['tag']}",
        f"Basin {c['basin']}",
        "",
        "Schedule of data to calculate sewer service charges and capacity fees.",
        "Prepare the schedule from the meter book, the rate ordinance, the capacity card, and the collections ledger.",
        "Read the cells down the page. Empty extension cells are left blank on purpose.",
        "",
        "Cell customer",
        c["customer_name"],
        "Cell account",
        c["account_id"],
        "Cell class wording",
        c["cue"],
        "Cell street",
        c["street"],
        "Cell unpaid prior balance",
        c["bal"],
        "Cell gallons billed",
        f"{c['gal']} gallons",
        "Cell sewer rate per 1000 gallons",
        f"{c['rate']} per 1000 gallons",
        "Cell equivalent capacity units",
        f"{c['units']} units",
        "Cell capacity fee per unit",
        f"{c['fee']} per unit",
    ])


RENDERERS = [
    doc_packet,
    doc_memo,
    doc_register,
    doc_ordinance,
    doc_notebook,
    doc_schedule,
]


def build_row(seed, i):
    cls, cue = ROTATION[i % len(ROTATION)]
    style = i % len(RENDERERS)
    year = 2024 + (digest_int(seed, f"{i}-year") % 3)
    num = 100000 + i * 1000 + (digest_int(seed, f"{i}-acct") % 1000)
    account_id = f"{PREFIXES[style]}-{num}"
    customer_name = NAMES[cls][digest_int(seed, f"{i}-name") % len(NAMES[cls])]
    if cls == "residential":
        units = 1 if i % 9 == 0 else 1 + (digest_int(seed, f"{i}-units") % 2)
        glo, ghi = 800, 24000
    elif cls == "commercial":
        units = 2 + (digest_int(seed, f"{i}-units") % 12)
        glo, ghi = 18000, 750000
    else:
        units = 5 + (digest_int(seed, f"{i}-units") % 36)
        glo, ghi = 120000, 6400000
    gallons = glo + (digest_int(seed, f"{i}-gal") % (ghi - glo + 1))
    banned_g = {1000, year, num, units}
    guard = 0
    while gallons in banned_g and guard < 40:
        gallons += 1
        guard += 1
    rate_cents = 225 + (digest_int(seed, f"{i}-rate") % (1899 - 225 + 1))
    if rate_cents % 100 == 0:
        rate_cents += 13
    rate_cents = nudge(rate_cents, {year, units, 1000})
    fee_cents = 7500 + (digest_int(seed, f"{i}-fee") % (350000 - 7500 + 1))
    fee_cents = nudge(fee_cents, {year, units, 1000, gallons})
    if i % 5 == 0:
        bal_cents = 0
    elif i % 5 == 1:
        bal_cents = -(150 + (digest_int(seed, f"{i}-bal") % 250000))
        bal_cents = nudge(bal_cents, {year, units, 1000, gallons})
    else:
        bal_cents = 100 + (digest_int(seed, f"{i}-bal") % 180000)
        bal_cents = nudge(bal_cents, {year, units, 1000, gallons})
    ctx = {
        "city": CITIES[i % len(CITIES)],
        "month": MONTHS[i % len(MONTHS)],
        "year": year,
        "mark": alpha_mark(i),
        "tag": TAGS[i % len(TAGS)],
        "basin": BASINS[i % len(BASINS)],
        "street": STREETS[i % len(STREETS)],
        "cue": cue,
        "customer_name": customer_name,
        "account_id": account_id,
        "bal": show_money(bal_cents, style),
        "units": str(units),
        "fee": show_money(fee_cents, style),
        "rate": show_money(rate_cents, style),
        "gal": str(gallons),
    }
    text = RENDERERS[style](ctx)
    account = {
        "account_id": account_id,
        "customer_name": customer_name,
        "class": cls,
        "metered_gallons": gallons,
        "base_rate_per_1000": as_float(rate_cents),
        "capacity_units": units,
        "capacity_fee_per_unit": as_float(fee_cents),
        "prior_balance": as_float(bal_cents),
    }
    if account_id not in text or customer_name not in text or cue not in text:
        raise RuntimeError("string fact missing")
    if not has_phrase(text, cue):
        raise RuntimeError("cue phrase missing")
    for other in ALL_CUES:
        if other != cue and has_phrase(text, other):
            raise RuntimeError("extra cue")
    if not present_token(text, str(gallons), True):
        raise RuntimeError("gallons missing")
    if not present_token(text, str(units), True):
        raise RuntimeError("units missing")
    if not present_token(text, fmt_money_body(rate_cents), False):
        raise RuntimeError("rate missing")
    if not present_token(text, fmt_money_body(fee_cents), False):
        raise RuntimeError("fee missing")
    if not present_token(text, fmt_money_body(bal_cents), False):
        raise RuntimeError("balance missing")
    ident = f"v-{TASK_TAG}-{i:02d}"
    body = ident[2:]
    if not (1 <= len(body) <= 40) or any(not (ch.isalnum() or ch == "-") for ch in body):
        raise RuntimeError("bad id")
    return {
        "id": ident,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"account": account},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    rows = [build_row(args.seed, i) for i in range(args.per_task)]
    seen_in = set()
    seen_id = set()
    counts = {}
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise RuntimeError("keys")
        folded = " ".join(row["input"].lower().split())
        if folded in seen_in or row["id"] in seen_id:
            raise RuntimeError("duplicate")
        seen_in.add(folded)
        seen_id.add(row["id"])
        key = wording_key(row["input"])
        counts[key] = counts.get(key, 0) + 1
    if len(rows) >= 2 and max(counts.values()) * 2 > len(rows):
        raise RuntimeError("wording")
    classes = {row["facts"]["account"]["class"] for row in rows}
    if len(rows) >= 2 and len(classes) < 2:
        raise RuntimeError("enum")
    for row in rows:
        print(json.dumps(row, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
