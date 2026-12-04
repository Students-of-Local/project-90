#!/usr/bin/env python3
"""Blind validation cases for collecting license fees."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 215

CATS = ("retail", "wholesale", "manufacturing")
CAT_CUES = {
    "retail": ("retail", "storefront"),
    "wholesale": ("wholesale", "distributor"),
    "manufacturing": ("manufacturing", "factory", "plant"),
}
LATE_CUES = {
    "yes": ("filed late", "late filing"),
    "no": ("filed on time", "on time"),
}
FIRST = (
    "Harbor", "Quillon", "Bramble", "Vesper", "Lumen", "Plover", "Sable",
    "Marrow", "Fielding", "Kestrel", "Dunmore", "Calder", "Ivy", "Rowan",
    "Nimble", "Tessera", "Ostler", "Penrose", "Quarry", "Willet",
)
SECOND = (
    "Supply", "Foods", "Metals", "Hardware", "Bakery", "Textiles", "Cabinets",
    "Provisions", "Mills", "Trading", "Goods", "Works", "Market", "Outfitters",
    "Grain", "Leather", "Glass", "Timber", "Paper", "Tools",
)
SUFFIX = ("Co", "LLC", "Inc")
FEES = (75, 90, 125, 150, 180, 225, 300, 450, 600, 875, 1100, 1500, 1750, 2250)
SURCH = (0, 2.5, 5, 7.5, 10, 12.5, 15, 20, 3, 8, 6, 4, 25, 1.5)
DECOYS = (7, 9, 11, 13, 14, 16, 17, 18, 19, 21, 22, 23, 27, 33, 41, 44)
N_APPS = (1, 2, 3, 4, 2, 3, 1, 4, 3, 2)
SCHEDULES = (
    "Regional Licensing Schedule 2026",
    "Millford Municipal Fee Card",
    "Port Annex License Rate Sheet",
    "Westbrook Clerk Fee Table",
    "Civic Center Licensing Rates",
    "Inland Permit Fee Schedule",
    "Quarterly License Rate Card",
    "North Ward License Fee Appendix",
    "Bower County License Rate Board",
    "Halden Clerk License Fee List",
)
FEE_STYLES = (
    "dollars", "sign", "usd", "dollars", "sign",
    "plain", "usd", "sign", "dollars", "plain",
)
TREES = (
    "clover", "maple", "cedar", "birch", "aspen", "willow", "holly", "laurel",
    "sorrel", "yarrow", "juniper", "alder", "poplar", "chestnut", "hickory",
    "dogwood", "redbud", "spruce", "fir", "hemlock",
)
TITLES = (
    "Licensing desk work order",
    "Clerk docket exhibit",
    "Note from the licensing desk",
    "Hand ledger for the license drawer",
    "Counter stub transcription",
    "Overnight tray note",
    "Municipal license billing set",
    "Counter intake form",
    "Rate card and register packet",
    "Batch cover with rate appendix",
)
INTROS = (
    "The duty officer shall collect fees for licenses accepted at this window.",
    "Collect fees for licenses listed on this exhibit before the drawer closes.",
    "Please collect fees for licenses in the intake for today and set the deposit aside.",
    "Use this ledger page to collect fees for licenses posted to the drawer.",
    "After the stubs are checked, collect fees for licenses from this counter batch.",
    "Morning duty is to collect fees for licenses left in the overnight tray.",
    "This billing set is how the office will collect fees for licenses.",
    "Complete this form to collect fees for licenses taken at the counter.",
    "Read the card and the register, then collect fees for licenses in this packet.",
    "Use the cover with the rate appendix to collect fees for licenses.",
)
PROSE = (
    "The licensing window held its regular weekday shift. Count only the applications clipped to this work order. Drafts that stayed in the side tray are outside this batch.",
    "The clerk pulled this exhibit from the docket book after the counter closed. Keep the pages in the order they were copied. A missing page would be marked in the margin.",
    "The desk sent this note so the cashier can post one deposit for the batch. The rate card named here is the card that was in force at intake.",
    "Entries were copied from the hand ledger in book order. Keep that order. The drawer copy stays with the batch until the deposit is sealed.",
    "Each stub was transcribed from the public counter. Keep the transcription in the order the stubs were stacked, face up.",
    "This note was left for the morning cashier beside the tray. The rate card was the one kept with the tray when the window closed.",
    "Municipal billing prepared these license bills from the intake register. The schedule cited here is the one adopted for this term.",
    "The duty clerk completed this counter form during intake. Lines that were not used were left empty on purpose.",
    "The rate card and the register travel as one packet. Both parts stay clipped until the deposit is sealed.",
    "The cover lists who applied. The appendix lists the rates. Keep them together so the two stay as one packet.",
)
RULES = (
    "Use the surcharge line that matches the activity on the application.",
    "Match each activity to the surcharge printed for it on the card.",
    "The surcharge for an application is the one written for its activity.",
    "Apply the surcharge entry that names the same activity as the record.",
    "Each stub takes the rate line for its operation.",
    "Pair each tray note with the copied rate for that operation.",
    "Each bill takes the surcharge for its operation class.",
    "The form rate for the kind of operation is the surcharge to use.",
    "The register row uses the card row for the same activity.",
    "The cover entry uses the appendix line for the same activity.",
)
TABLE_H = (
    "Surcharge lines on that card:",
    "Activity surcharges printed on the card:",
    "Surcharges written on the card:",
    "Surcharge entries in the ledger caption:",
    "Rate lines copied from the card:",
    "Rates copied from the card:",
    "Surcharges cited for these bills:",
    "Rates printed on the form:",
    "Rows on the rate card:",
    "Lines in the appendix:",
)
APP_H = (
    "Received applications, in the order taken:",
    "Exhibit order:",
    "Applications named in the note:",
    "Ledger records, book order:",
    "Stub order, face up:",
    "Tray order:",
    "Bills in packet order:",
    "Applications entered on the form:",
    "Register, in entry order:",
    "Cover list, in the order written:",
)
CLOSINGS = (
    "Seal the deposit with this work order once the fees are collected.",
    "Return the exhibit to the docket book after the fees are collected.",
    "The deposit slip is the record of collection.",
    "Initial the ledger after collection.",
    "Bundle the stubs behind this transcription.",
    "Leave the deposit on the tray for the supervisor.",
    "Send the paid bills to the license folder.",
    "Place the form with the daily deposit.",
    "Keep the card and the register together in the packet.",
    "Leave the appendix with the cover after collection.",
)
DECOY_LABELS = (
    "Pages in the jacket",
    "Badge on the clipboard",
    "Hooks on the wall",
    "Tabs on the folder",
    "Clips in the tin",
    "Pencils in the cup",
    "Boxes on the shelf",
    "Stamps in the drawer",
    "Ribbons in the bin",
    "Cards in the rack",
)
COLORS = (
    "green", "blue", "tan", "gray", "ivory",
    "rust", "olive", "navy", "amber", "plum",
)
SCHED_PATTERNS = (
    "{name}",
    "Rate card heading: {name}",
    "The card in force is headed {name}.",
    "Ledger caption: {name}",
    "Card title on the stub pack: {name}",
    "The card kept with the tray is headed {name}.",
    "Schedule cited on the bills: {name}",
    "Form heading: {name}",
    "The card is titled {name}.",
    "Appendix heading: {name}",
)
FEE_PATTERNS = (
    "Every license application pays {fee} before its activity surcharge.",
    "The rate card names {fee} as the charge each application pays.",
    "Assess {fee} on every application, then the activity surcharge.",
    "Enter {fee} for each license as the schedule charge.",
    "Counter rule: each license pays {fee} from this card.",
    "The figure every application pays is {fee}.",
    "Post {fee} against each license before the surcharge.",
    "Amount every application pays: {fee}.",
    "Both copies show {fee} as the charge on every application.",
    "Appendix rate: {fee} is paid by every application.",
)
TABLE_PATTERNS = (
    "{cue} surcharge {pct}",
    "The activity {cue} carries {pct}.",
    "For {cue}, the surcharge reads {pct}.",
    "Entry {cue} at {pct}",
    "Rate line {cue} {pct}",
    "Copied rate {cue} listed at {pct}.",
    "Bill activity {cue} surcharge {pct}",
    "Form rate for {cue} is {pct}.",
    "Card row {cue} {pct}",
    "Appendix line for {cue} is {pct}.",
)


def draw_uint(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def uint(self):
        value = draw_uint(self.seed, self.n)
        self.n += 1
        return value


def as_num(value):
    number = float(value)
    if number.is_integer():
        return int(number)
    return float(f"{number:.1f}")


def fmt_pct(value, spelled):
    number = float(value)
    if number.is_integer():
        token = str(int(number))
    else:
        token = f"{number:.1f}"
    if spelled:
        return token + " percent"
    return token + "%"


def fmt_fee(amount, style):
    grouped = f"{int(amount):,}"
    if style == "dollars":
        return grouped + " dollars"
    if style == "sign":
        return "$" + grouped
    if style == "usd":
        return "USD " + grouped
    return grouped


def batch_name(index):
    primary = TREES[index % len(TREES)]
    if index < len(TREES):
        return primary
    secondary = TREES[(index // len(TREES)) % len(TREES)]
    return primary + " " + secondary


def make_name(bag, slot, used):
    first = FIRST[bag.uint() % len(FIRST)]
    second = SECOND[bag.uint() % len(SECOND)]
    suffix = SUFFIX[slot % 3]
    name = f"{first} {second} {suffix}"
    if name in used:
        for alt in FIRST:
            cand = f"{alt} {second} {suffix}"
            if cand not in used:
                name = cand
                break
    used.add(name)
    return name


def cue_for(kind, cat):
    cues = CAT_CUES[cat]
    slot = kind % 3
    if slot == 0:
        return cues[0]
    if slot == 1:
        return cues[-1]
    return cues[1]


def late_value(kind, slot):
    if kind == 0:
        return "no"
    if kind == 1 or kind == 6:
        return "yes"
    if slot % 2 == 0:
        return "no"
    return "yes"


def fmt_app(kind, app):
    name = app["applicant"]
    cue = app["cue"]
    late = app["late_cue"]
    if kind == 0:
        return f"Business: {name}\nActivity: {cue}\nFiling desk: {late}"
    if kind == 1:
        return f"Clerk mark ({late}). Activity on the papers: {cue}. Applicant: {name}."
    if kind == 2:
        return f"We took an application from {name}. The operation is {cue}. The mark is {late}."
    if kind == 3:
        return f"Recorded {name} under activity {cue}. Margin mark: {late}."
    if kind == 4:
        return f"Stub for {name}. Operation is {cue}. Stamp reads {late}."
    if kind == 5:
        return f"In the tray: {name}. Operation listed as {cue}. Note says {late}."
    if kind == 6:
        return f"Bill to {name}. Operation class {cue}. Intake mark {late}."
    if kind == 7:
        return f"Name on the application: {name}\nKind of operation: {cue}\nClerk stamp: {late}"
    if kind == 8:
        return f"Register row for {name}, activity {cue}, with the clerk mark {late}."
    return f"Cover entry {name}; activity {cue}; {late}."


def schedule_line(kind, name):
    return SCHED_PATTERNS[kind].format(name=name)


def fee_sentence(kind, fee):
    return FEE_PATTERNS[kind].format(fee=fee)


def table_block(kind, table):
    lines = [TABLE_PATTERNS[kind].format(cue=cue, pct=pct) for cue, pct in table]
    return TABLE_H[kind] + "\n" + "\n".join(lines)


def app_block(kind, apps):
    body = "\n\n".join(fmt_app(kind, app) for app in apps)
    return APP_H[kind] + "\n" + body


def footer_line(kind, case):
    return (
        f"Batch {case['batch']}. {DECOY_LABELS[kind]}: {case['decoy']}. "
        f"Folder color: {COLORS[kind]}."
    )


def card_parts(kind, case):
    sched = schedule_line(kind, case["schedule"])
    fee = fee_sentence(kind, case["fee_txt"])
    rule = RULES[kind]
    table = table_block(kind, case["table"])
    rest = (
        [fee, rule, table],
        [fee, table, rule],
        [table, fee, rule],
        [table, rule, fee],
        [rule, fee, table],
        [rule, table, fee],
        [fee, table, rule],
        [table, fee, rule],
        [rule, table, fee],
        [table, rule, fee],
    )[kind]
    return [sched] + rest


def document(kind, case):
    title = TITLES[kind]
    intro = INTROS[kind]
    prose = PROSE[kind]
    if kind % 2 == 0:
        head = [title, intro, prose]
        middle = card_parts(kind, case) + [app_block(kind, case["apps"])]
    else:
        head = [title, prose, intro]
        middle = [app_block(kind, case["apps"])] + card_parts(kind, case)
    tail = [CLOSINGS[kind], footer_line(kind, case)]
    parts = [part.strip() for part in head + middle + tail]
    return "\n\n".join(parts) + "\n"


def build(bag, index):
    kind = index % 10
    n_apps = N_APPS[kind]
    spelled = kind % 2 == 1
    fee = FEES[bag.uint() % len(FEES)]
    if kind == 0:
        fee = 85
    elif kind == 4:
        fee = 1250
    elif kind == 6:
        fee = 2500
    used = set()
    surcharge_of = {}
    cue_of = {}
    apps = []
    for slot in range(n_apps):
        cat = CATS[(kind + slot) % 3]
        if kind == 6:
            cat = "manufacturing"
        if cat not in cue_of:
            cue_of[cat] = cue_for(kind, cat)
        if cat not in surcharge_of:
            drawn = SURCH[bag.uint() % len(SURCH)]
            if len(surcharge_of) == 0 and kind == 3:
                drawn = 0
            elif len(surcharge_of) == 0 and kind == 2:
                drawn = 2.5
            elif len(surcharge_of) == 0 and kind == 9:
                drawn = 12.5
            spins = 0
            while drawn in surcharge_of.values() and spins < len(SURCH):
                drawn = SURCH[(SURCH.index(drawn) + 1) % len(SURCH)]
                spins += 1
            surcharge_of[cat] = drawn
        late = late_value(kind, slot)
        phrases = LATE_CUES[late]
        late_cue = phrases[0] if kind % 2 == 0 else phrases[-1]
        apps.append({
            "applicant": make_name(bag, slot, used),
            "category": cat,
            "surcharge_percent": as_num(surcharge_of[cat]),
            "late": late,
            "cue": cue_of[cat],
            "late_cue": late_cue,
        })
    seen = []
    for app in apps:
        if app["cue"] not in [item[0] for item in seen]:
            seen.append((app["cue"], fmt_pct(app["surcharge_percent"], spelled)))
    if kind % 3 == 1:
        seen.reverse()
    case = {
        "schedule": SCHEDULES[kind],
        "fee_txt": fmt_fee(fee, FEE_STYLES[kind]),
        "apps": apps,
        "table": seen,
        "batch": batch_name(index),
        "decoy": DECOYS[bag.uint() % len(DECOYS)],
    }
    facts_apps = []
    for app in apps:
        facts_apps.append({
            "applicant": app["applicant"],
            "category": app["category"],
            "surcharge_percent": app["surcharge_percent"],
            "late": app["late"],
        })
    return {
        "id": f"v-{SAMPLE_NO}-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": document(kind, case),
        "facts": {
            "schedule_name": SCHEDULES[kind],
            "base_fee": as_num(fee),
            "applications": facts_apps,
        },
    }


def main(argv):
    parser = argparse.ArgumentParser(
        description="Print blind validation cases for license fee collection."
    )
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args(argv)
    bag = Bag(args.seed)
    for index in range(args.per_task):
        row = build(bag, index)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
