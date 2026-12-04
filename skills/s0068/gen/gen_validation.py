#!/usr/bin/env python3
"""Blind validation cases for loss-prevention exception and cash reviews."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 68

FIRST = [
    "Helen", "Marcus", "Priya", "Jonah", "Elena", "Andre", "Ruth", "Calvin",
    "Nora", "Felix", "Iris", "Hugo", "Celia", "Patrick", "June", "Seth",
    "Marisol", "Owen", "Greta", "Nolan", "Camille", "Wesley", "Adele", "Tomas",
    "Lila", "Henry", "Simone", "Victor", "Edith", "Joel",
]
LAST = [
    "Cho", "Adler", "Brooks", "Ibarra", "Singh", "Holt", "Keller", "Duval",
    "Marsh", "Okada", "Brennan", "Vogel", "Santos", "Ellison", "Kline", "Paredes",
    "Yamamoto", "Frost", "Delgado", "Navarro", "Berg", "Quinn", "Walsh", "Petty",
    "Lang", "Harrow", "Beltran", "Costa", "Pfeiffer", "Lind",
]
STORES = [
    "Harbor and Vine Market", "Red Cedar Outfitters", "North Glass Grocery",
    "Copper Kettle Hardware", "Bright Elm Pharmacy", "Low Bridge General",
    "West Orchard Market", "Pine Switch Supply", "Little Basin Foods",
    "Goldfinch Home Goods",
]
TOWNS = [
    "Bramble Ford", "Keene Hollow", "North Sable", "Vesper Bay", "Old Wick",
    "Cedar Notch", "Rowan Ferry", "Glass Harbor", "Dunfield", "Amber Cross",
]
MONTHS = [
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
]
SHIFTS = ["opening", "midday", "afternoon", "evening", "closing"]
SEALS = [
    "indigo", "amber", "scarlet", "olive", "cobalt", "maroon", "ivory",
    "copper", "slate", "violet",
]
REG_PREFIX = [
    "Register", "Front Lane", "SCO", "Service Desk", "Jewelry Counter",
    "Pickup Lane", "Customer Service", "Drive Up", "Tobacco Counter",
    "Courtesy Desk", "Bakery Case", "Photo Desk",
]
TYPE_CUES = {
    "void": "Void",
    "refund": "Refund",
    "discount_override": "Discount Override",
    "no_sale": "No Sale",
}
APPROVAL_CUES = {
    "yes": "Approved by manager",
    "no": "No manager approval",
}
TITLES = [
    "Closing memorandum",
    "Cash office envelope",
    "Shift handoff",
    "District visit folder",
    "Deposit bag insert",
    "Front end binder page",
    "Night audit bundle",
    "Lane clipboard",
    "Loss prevention inbox print",
    "Register close file",
]
ASKS = [
    "Review the loss prevention exception report and the cash discrepancies in this packet for adherence to the guidelines.",
    "Adherence to the guidelines has to be checked on both the exception report and the cash discrepancies before the bag is sealed.",
    "The loss prevention manager reviews the exception report together with the cash discrepancies to confirm adherence to the guidelines.",
    "Use the guidelines to review the exception report and the cash discrepancies for adherence.",
    "This packet is the exception report and the cash discrepancy log. Review both for adherence to the guidelines.",
    "Guideline adherence is why this exception report and these cash discrepancies are clipped together for review.",
    "Review adherence to the guidelines using the exception report and the cash discrepancies from the shift.",
    "The clipboard holds the exception report and the cash discrepancies for a guideline adherence review.",
    "Inbox item: review the exception report and the cash discrepancies for adherence to the guidelines.",
    "Close file for a review of the exception report and the cash discrepancies for adherence to the guidelines.",
]
SECTION_ORDER = [
    ["guide", "exc", "draw"],
    ["draw", "guide", "exc"],
    ["exc", "draw", "guide"],
    ["guide", "draw", "exc"],
    ["exc", "guide", "draw"],
    ["draw", "exc", "guide"],
    ["guide", "exc", "draw"],
    ["exc", "draw", "guide"],
    ["draw", "guide", "exc"],
    ["exc", "guide", "draw"],
]
RULE_ORDER = [
    ["esc", "appr", "tol"],
    ["appr", "tol", "esc"],
    ["tol", "appr", "esc"],
    ["appr", "esc", "tol"],
    ["esc", "tol", "appr"],
    ["tol", "esc", "appr"],
    ["appr", "esc", "tol"],
    ["esc", "tol", "appr"],
    ["tol", "appr", "esc"],
    ["esc", "appr", "tol"],
]
LIMIT_ORDERS = [
    ["no_sale", "discount_override", "refund", "void"],
    ["refund", "void", "no_sale", "discount_override"],
    ["discount_override", "no_sale", "void", "refund"],
    ["void", "no_sale", "refund", "discount_override"],
    ["refund", "discount_override", "void", "no_sale"],
    ["no_sale", "void", "discount_override", "refund"],
    ["discount_override", "refund", "no_sale", "void"],
    ["void", "refund", "no_sale", "discount_override"],
    ["no_sale", "refund", "void", "discount_override"],
    ["discount_override", "void", "refund", "no_sale"],
]
GUIDE_TITLES = [
    "Cash-handling standard copied from the lane binder",
    "Lane card transcript",
    "Posted standard, handoff copy",
    "Guideline excerpt for the site folder",
    "Standard tucked into the deposit bag",
    "Binder page, cash-handling standard",
    "Night audit copy of the standard",
    "Clipboard card, cash-handling standard",
    "Inbox copy of the store standard",
    "Close-file copy of the standard",
]
TOL_RULES = [
    "A drawer whose over or short is {tol} or smaller is within tolerance.",
    "Within tolerance covers a drawer over or short of {tol} or smaller.",
    "The drawer is within tolerance when the over or short is {tol} or smaller.",
    "If the over or short is {tol} or smaller, call the drawer within tolerance.",
    "An over or short of {tol} or smaller leaves the drawer within tolerance.",
    "Keep the drawer within tolerance for an over or short of {tol} or smaller.",
    "Within tolerance applies to an over or short of {tol} or smaller.",
    "The over or short is within tolerance at {tol} or smaller.",
    "Mark the drawer within tolerance for any over or short of {tol} or smaller.",
    "A drawer over or short of {tol} or smaller remains within tolerance.",
]
ESC_RULES = [
    "A drawer over or short above {esc} must be escalated to the loss prevention manager.",
    "Escalate a drawer to the loss prevention manager when the over or short is above {esc}.",
    "Escalation sends the drawer to the loss prevention manager when the over or short is above {esc}.",
    "Send the drawer to the loss prevention manager for escalation if the over or short is above {esc}.",
    "Escalation to the loss prevention manager starts when the over or short is above {esc}.",
    "Any over or short above {esc} is escalated to the loss prevention manager.",
    "Above {esc}, the over or short is escalated to the loss prevention manager.",
    "The loss prevention manager is the escalation point for an over or short above {esc}.",
    "Escalate to the loss prevention manager on an over or short above {esc}.",
    "An over or short above {esc} goes to the loss prevention manager for escalation.",
]
APPR_RULES = [
    "An exception row whose total is above {appr} needs a manager's signature.",
    "Exception rows with a total above {appr} need a manager's signature.",
    "A manager's signature is required on an exception row with a total above {appr}.",
    "When an exception row total is above {appr}, the row needs a manager's signature.",
    "A manager's signature is required for an exception row total above {appr}.",
    "Any exception row total above {appr} needs a manager's signature before that row follows the guideline.",
    "The exception row needs a manager's signature when its total is above {appr}.",
    "Above {appr}, the exception row total needs a manager's signature.",
    "A manager's signature is the requirement for an exception row total above {appr}.",
    "An exception total above {appr} needs a manager's signature on that row.",
]
ABS_RULES = [
    "Judge each register on its own. The over or short is the size of the difference between POS expected cash and the cash counted in the drawer.",
    "Each register stands alone. Take the size of the gap between POS expected cash and counted cash as the over or short.",
    "Do not add registers together. The over or short on a register is the size of the difference between POS expected cash and counted cash.",
    "Review one register at a time. Over or short means the size of the difference between POS expected cash and the counted cash.",
    "The over or short ignores which side the drawer is on and uses the size of the difference between POS expected cash and counted cash. Judge each register alone.",
    "For each register, the over or short is how far counted cash sits from POS expected cash, as a size, not a signed figure.",
    "Use the size of the difference between counted cash and POS expected cash. That size is the over or short for that register alone.",
    "Counted cash minus POS expected cash is not the test. The test uses the size of that difference, one register at a time.",
    "Each drawer is its own cash discrepancy. Measure the size of the difference between POS expected cash and counted cash.",
    "The cash discrepancy on a register is the size of the difference between POS expected cash and counted cash, reviewed on its own.",
]
GAP_RULES = [
    "An over or short larger than tolerance, but not above the escalation figure, is outside tolerance and is not escalated.",
    "Missing tolerance is not, by itself, an escalation. Escalation happens only above the escalation figure.",
    "The drawer can sit outside tolerance and still stay off the escalation list when the over or short is not above the escalation figure.",
    "Do not treat a miss of tolerance as an escalation unless the over or short is above the escalation figure.",
    "Outside tolerance and escalation are separate tests. Only an over or short above the escalation figure is escalated.",
    "A drawer may fail tolerance and still not be escalated, as long as the over or short is not above the escalation figure.",
    "Escalation is the higher bar. Falling outside tolerance does not escalate the drawer unless the over or short is above the escalation figure.",
    "If the drawer is outside tolerance but the over or short is not above the escalation figure, keep it in the store file and do not escalate it.",
    "The tolerance test and the escalation test are different. Escalate only above the escalation figure.",
    "Not every tolerance miss is escalated. Escalate only when the over or short is above the escalation figure.",
]
APPR_EDGES = [
    "A row total that is not above the signature figure does not need a manager's signature. When the total is above it, the row follows this test only if a manager's signature is on the row.",
    "Hitting the signature figure exactly is not above it, so a manager's signature is not required. Above that figure, the row needs a manager's signature.",
    "Only an exception total above the signature figure is held for a manager's signature. A total at the figure is not above it.",
    "The signature test fails only when the exception total is above the figure and a manager's signature is missing.",
    "A manager's signature is extra paperwork when the total is not above the figure, and it is required when the total is above the figure.",
    "Do not fail a row for a missing manager's signature unless the row total is above the signature figure.",
    "Exact equality with the signature figure does not demand a manager's signature. Anything above it does.",
    "If the exception total is above the figure, a manager's signature has to be on that row or the row misses the guideline.",
    "The signature figure is a strict above test: a manager's signature is required only above it.",
    "Missing a manager's signature matters when the exception total is above the figure, and it does not matter when the total is not above the figure.",
]
COUNT_EDGES = [
    "Judge each exception row on its own count. A count above the maximum for that kind does not adhere. Matching the maximum still adheres.",
    "Do not add counts across associates. Each row is that associate's count, and a count above the maximum misses the guideline while a count at the maximum still adheres.",
    "The cap is per associate and per shift on that row. Going above the maximum fails. Landing on the maximum still adheres.",
    "Each report row carries its own count for one associate. Above the maximum fails adherence. The maximum itself still adheres.",
    "Compare the row's own count with the maximum for its kind. Higher than the maximum does not adhere. The maximum itself does.",
    "One associate's row is not combined with another associate. A count above the posted maximum fails, and a count equal to the maximum adheres.",
    "The maximum is the most one associate may have on that kind for the shift. Above it, the row does not adhere. At it, the row still adheres.",
    "Use the count printed on the row, not a sum of rows. Above the maximum fails adherence, and the maximum itself passes.",
    "Caps are not storewide. Each associate's own count adheres at the maximum and does not adhere above it.",
    "A row follows the count guideline when its count is not above the maximum for that kind. Above the maximum, it does not.",
]
CAP_RULES = [
    "The maximum {cue} count for one associate on one shift is {n} each.",
    "One associate may record at most {n} each on {cue} during the shift.",
    "Shift maximum for {cue} is {n} each per associate.",
    "{cue} is capped at {n} each for one associate on the shift.",
    "For {cue}, one associate is at most {n} each on the shift.",
    "Per associate, the {cue} maximum on the shift is {n} each.",
    "A single associate stays inside the {cue} maximum at {n} each on the shift.",
    "The shift allows one associate {n} each for {cue} at most.",
    "{cue} maximum per associate per shift: {n} each.",
    "Count of {cue} for one associate cannot go above {n} each on the shift.",
]
BOOKS = [
    "Each money figure is the system decimal followed by the same dollars in parentheses. The parenthetical repeats that amount and is not a second amount.",
    "Read a money figure once: the plain decimal is the system amount, and the dollar sign in parentheses is that same amount again.",
    "Parentheses after a system decimal restate the same dollars with a currency sign. They do not add another figure.",
    "The currency form in parentheses is a repeat of the system decimal beside it, not an extra amount.",
    "Where a decimal is followed by a parenthetical dollar amount, both printings are the same money figure.",
    "System decimals and the parenthetical currency amounts are paired copies of one figure, not two figures to add.",
    "A parenthetical dollar amount copies the system decimal it follows. Count that pair as one money figure.",
    "Do not add the parenthetical to the system decimal. It is the same amount written with a currency sign.",
    "The booklet prints money as a system decimal and repeats it in parentheses with a dollar sign.",
    "Treat the decimal and the parenthetical currency amount as two printings of one figure.",
]
EXC_TITLES = [
    "Loss prevention exception report",
    "Associate exception journal",
    "Exception lines from the register log",
    "Shift exception sheet",
    "Attached exception export",
    "Page two, exception report",
    "Night audit exception list",
    "Clipboard exception lines",
    "Inbox exception printout",
    "Close file exception report",
]
EXC_INTROS = [
    "Each line of this exception report names one associate, one kind, how many times, the line total, and the signature note.",
    "The exception report is a journal. Each entry names the associate, the kind, how many times, the line total, and the signature note.",
    "Register-log exception report. Every line carries the associate, the kind, how many times, the line total, and the signature note.",
    "Sheet of exception report rows. A row names the associate, the kind, how many times, the line total, and the signature note.",
    "Export of the exception report. Each row has the associate, the kind, how many times, the line total, and the signature note.",
    "This page is the exception report. Each block names the associate, the kind, how many times, the line total, and the signature note.",
    "Night list from the exception report. Each item names the associate, the kind, how many times, the line total, and the signature note.",
    "Clipboard copy of the exception report. Each line names the associate, the kind, how many times, the line total, and the signature note.",
    "Printout of the exception report. Each entry names the associate, the kind, how many times, the line total, and the signature note.",
    "Close copy of the exception report. Each line names the associate, the kind, how many times, the line total, and the signature note.",
]
LEGENDS = [
    "Signature notes use the words Approved by manager or the words No manager approval.",
    "A signed row says Approved by manager and an unsigned row says No manager approval.",
    "The report prints Approved by manager when a manager signed, and No manager approval when nobody signed.",
    "Read Approved by manager as the signature on the row, and No manager approval as no signature on the row.",
    "The signature note is printed as Approved by manager or as No manager approval.",
    "Approved by manager means the row has a manager's signature. No manager approval means it does not.",
    "On this report, Approved by manager records the signature and No manager approval records that it is missing.",
    "The note Approved by manager is the signed status. The note No manager approval is the unsigned status.",
    "Rows are marked Approved by manager if signed and No manager approval if not signed.",
    "Use Approved by manager for a signed row and No manager approval for an unsigned row.",
]
DRAW_TITLES = [
    "Cash count log",
    "Drawer tickets",
    "Register count tape",
    "Cash discrepancy sheet",
    "Count strip in the deposit bag",
    "Page one, drawer log",
    "Night cash count",
    "Separate register tickets",
    "Inbox cash count",
    "Close tape",
]
DRAW_INTROS = [
    "Cash discrepancies. Each register line states POS expected cash and the cash counted in the drawer.",
    "Cash discrepancies on the tickets. Each ticket states the cash counted in the drawer and the POS expected cash.",
    "Cash discrepancies from the tape. Each line states POS expected cash, counted cash, and the register.",
    "Cash discrepancies on this sheet. Each line states counted cash and POS expected cash for the register.",
    "Cash discrepancies clipped to the bag. Each line states POS expected cash and counted cash for the register.",
    "Cash discrepancies on page one. Each block states counted cash, POS expected cash, and the register.",
    "Cash discrepancies from the night count. Each line states POS expected cash and counted cash at the register.",
    "Cash discrepancies, one ticket per register. Each ticket states counted cash and POS expected cash.",
    "Cash discrepancies in the inbox print. Each line states POS expected cash and counted cash for the register.",
    "Cash discrepancies on the close tape. Each line states POS expected cash, counted cash, and the register.",
]
PROFILES = [
    {
        "band": "normal",
        "exceptions": [
            ("void", "over", "under", "yes"),
            ("refund", "at", "over", "no"),
            ("discount_override", "under", "over", "no"),
            ("no_sale", "at", "zero", "no"),
        ],
        "drawers": ["exact", "short_within", "over_esc_over", "at_tol_short"],
    },
    {
        "band": "normal",
        "exceptions": [
            ("void", "under", "under", "yes"),
            ("refund", "under", "under", "no"),
        ],
        "drawers": ["exact", "at_tol_over"],
    },
    {
        "band": "normal",
        "exceptions": [
            ("void", "over1", "over", "yes"),
            ("refund", "over", "over", "no"),
            ("discount_override", "over", "over", "no"),
            ("no_sale", "over", "zero", "yes"),
        ],
        "drawers": ["over_esc_one_over", "over_esc_short", "over_esc_over"],
    },
    {
        "band": "normal",
        "exceptions": [
            ("void", "at", "equal", "no"),
            ("refund", "at", "penny_over", "yes"),
            ("discount_override", "at", "under", "yes"),
        ],
        "drawers": ["at_tol_over", "at_esc_short", "between_over"],
    },
    {
        "band": "normal",
        "exceptions": [
            ("discount_override", "over", "over", "no"),
        ],
        "drawers": ["over_esc_short"],
    },
    {
        "band": "normal",
        "exceptions": [
            ("void", "over", "over", "yes"),
            ("refund", "at", "under", "no"),
            ("discount_override", "under", "equal", "yes"),
            ("no_sale", "over", "zero", "no"),
            ("void", "at", "under", "no"),
            ("refund", "under", "over", "yes"),
        ],
        "drawers": [
            "exact", "short_within", "between_short", "at_esc_over", "over_esc_over",
        ],
    },
    {
        "band": "normal",
        "exceptions": [
            ("refund", "over", "over", "no"),
            ("refund", "at", "under", "yes"),
            ("no_sale", "over1", "zero", "no"),
        ],
        "drawers": ["short_within", "between_short", "over_esc_short"],
    },
    {
        "band": "normal",
        "exceptions": [
            ("void", "over", "equal", "yes"),
            ("void", "under", "over", "no"),
            ("discount_override", "at", "over", "yes"),
            ("discount_override", "over1", "under", "no"),
        ],
        "drawers": ["over_within", "at_tol_over", "over_esc_over"],
    },
    {
        "band": "penny",
        "exceptions": [
            ("refund", "at", "under", "no"),
            ("no_sale", "under", "zero", "yes"),
            ("void", "over1", "penny_over", "no"),
        ],
        "drawers": ["one_cent_short", "at_tol_short"],
    },
    {
        "band": "large",
        "exceptions": [
            ("discount_override", "over", "over", "no"),
            ("void", "at", "under", "yes"),
        ],
        "drawers": ["between_over", "over_esc_short"],
    },
]


class Rng:
    def __init__(self, seed, n):
        self.seed = str(seed)
        self.n = str(n)
        self.block = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.at = 0

    def byte(self):
        if self.at >= len(self.block):
            self.block = hashlib.sha256(self.block + f"{self.seed}-{self.n}".encode()).digest()
            self.at = 0
        value = self.block[self.at]
        self.at += 1
        return value

    def randint(self, lo, hi):
        span = hi - lo + 1
        val = (self.byte() << 8) + self.byte()
        return lo + (val % span)

    def pick(self, options):
        return options[self.byte() % len(options)]

    def shuffle(self, options):
        pool = list(options)
        out = []
        while pool:
            out.append(pool.pop(self.randint(0, len(pool) - 1)))
        return out


def cents_to_number(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    whole, frac = divmod(cents, 100)
    return json.loads(f"{sign}{whole}.{frac:02d}")


def pretty(amount):
    token = json.dumps(amount)
    if token.startswith("-"):
        sign = "-"
        body = token[1:]
    else:
        sign = ""
        body = token
    if "." in body:
        whole, frac = body.split(".", 1)
        frac = (frac + "00")[:2]
    else:
        whole, frac = body, "00"
    shown = f"{int(whole):,}.{frac}"
    return f"{token} ({sign}${shown})"


def has_number(text, value):
    token = json.dumps(value)
    n = len(token)
    start = 0
    while True:
        j = text.find(token, start)
        if j < 0:
            return False
        left = text[j - 1] if j else " "
        right = text[j + n] if j + n < len(text) else " "
        if left not in "0123456789.,-" and right not in "0123456789.":
            return True
        start = j + 1


def has_phrase(text, phrase):
    n = len(phrase)
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        left = text[j - 1] if j else " "
        right = text[j + n] if j + n < len(text) else " "
        if (not left.isalnum()) and (not right.isalnum()):
            return True
        start = j + 1


def people(rng, count):
    found = []
    used = set()
    spins = 0
    while len(found) < count:
        spins += 1
        if spins > 10000:
            sys.exit("names")
        name = rng.pick(FIRST) + " " + rng.pick(LAST)
        if name in used:
            continue
        used.add(name)
        found.append(name)
    return found


def register_labels(rng, count):
    prefixes = rng.shuffle(REG_PREFIX)
    numbers = rng.shuffle([1, 2, 3, 4, 5, 6, 7, 8, 9])
    return [prefixes[i] + " " + str(numbers[i]) for i in range(count)]


def pick_thresholds(rng, band):
    if band == "penny":
        tol = rng.pick([25, 50, 75, 100])
        esc = tol + rng.pick([200, 500, 1000])
        appr = rng.pick([2000, 3500, 5000])
    elif band == "large":
        tol = rng.pick([500, 1000, 2500])
        esc = tol + rng.pick([5000, 10000, 20000])
        appr = rng.pick([25000, 50000, 100000, 250000])
    else:
        tol = rng.pick([100, 150, 200, 250, 300, 500, 1000])
        esc = tol + rng.pick([1000, 1500, 2000, 3500, 5000])
        appr = rng.pick([2500, 4000, 5000, 7500, 10000, 15000, 20000])
    return tol, esc, appr


def pick_limits(rng):
    return {
        "void": rng.randint(2, 6),
        "refund": rng.randint(2, 5),
        "discount_override": rng.randint(2, 4),
        "no_sale": rng.randint(2, 7),
    }


def count_for(rng, limit, mode):
    if mode == "under":
        return rng.randint(1, limit - 1)
    if mode == "at":
        return limit
    if mode == "over":
        return limit + rng.randint(1, 3)
    if mode == "over1":
        return limit + 1
    sys.exit("count mode")


def amount_for(rng, appr_cents, mode):
    if mode == "zero":
        return 0
    if mode == "equal":
        return appr_cents
    if mode == "penny_over":
        return appr_cents + 1
    if mode == "under":
        return rng.randint(1, appr_cents - 1)
    if mode == "over":
        return appr_cents + rng.randint(25, 25000)
    sys.exit("amount mode")


def make_drawer(rng, tol_c, esc_c, mode, label, band):
    if mode == "exact":
        delta, sign = 0, 1
    elif mode in ("short_within", "over_within"):
        delta = rng.randint(1, tol_c - 1)
        sign = -1 if mode.startswith("short") else 1
    elif mode in ("at_tol_short", "at_tol_over"):
        delta = tol_c
        sign = -1 if mode.endswith("short") else 1
    elif mode in ("between_short", "between_over"):
        delta = rng.randint(tol_c + 1, esc_c - 1)
        sign = -1 if mode.endswith("short") else 1
    elif mode in ("at_esc_short", "at_esc_over"):
        delta = esc_c
        sign = -1 if "short" in mode else 1
    elif mode in ("over_esc_short", "over_esc_over"):
        delta = esc_c + rng.randint(1, 7500)
        sign = -1 if "short" in mode else 1
    elif mode == "one_cent_short":
        delta, sign = 1, -1
    elif mode == "over_esc_one_over":
        delta, sign = esc_c + 1, 1
    else:
        sys.exit("drawer mode")
    if band == "large":
        floor, span = 750000, 2000000
    else:
        floor, span = 15000, 350000
    expected = rng.randint(delta + floor, delta + floor + span)
    counted = expected + sign * delta
    return {
        "register": label,
        "expected_cash": cents_to_number(expected),
        "counted_cash": cents_to_number(counted),
    }


def build(seed, index):
    rng = Rng(seed, index)
    profile = PROFILES[index % len(PROFILES)]
    tol_c, esc_c, appr_c = pick_thresholds(rng, profile["band"])
    limits = pick_limits(rng)
    names = people(rng, len(profile["exceptions"]) + 1)
    labels = register_labels(rng, len(profile["drawers"]))
    exceptions = []
    for spec, name in zip(profile["exceptions"], names[1:]):
        kind, count_mode, amount_mode, approved = spec
        exceptions.append({
            "associate": name,
            "exception_type": kind,
            "count": count_for(rng, limits[kind], count_mode),
            "total_amount": cents_to_number(amount_for(rng, appr_c, amount_mode)),
            "approved": approved,
        })
    drawers = []
    for mode, label in zip(profile["drawers"], labels):
        drawers.append(make_drawer(rng, tol_c, esc_c, mode, label, profile["band"]))
    facts = {
        "cash_tolerance": cents_to_number(tol_c),
        "cash_escalation": cents_to_number(esc_c),
        "approval_threshold": cents_to_number(appr_c),
        "count_limits": limits,
        "exceptions": exceptions,
        "drawers": drawers,
    }
    meta = {
        "store": rng.pick(STORES),
        "town": rng.pick(TOWNS),
        "shift": rng.pick(SHIFTS),
        "supervisor": names[0],
        "seal": SEALS[index % len(SEALS)],
        "month": rng.pick(MONTHS),
        "day": rng.randint(1, 28),
        "year": rng.pick([2024, 2025, 2026]),
        "store_no": rng.randint(101, 899),
        "title": TITLES[index % len(TITLES)],
        "ask": ASKS[index % len(ASKS)],
    }
    return facts, meta


def how_many(count):
    if count == 1:
        return "1 time"
    return str(count) + " times"


def one_exc(style, row):
    name = row["associate"]
    cue = TYPE_CUES[row["exception_type"]]
    how = how_many(row["count"])
    amt = pretty(row["total_amount"])
    mark = APPROVAL_CUES[row["approved"]]
    if style == 0:
        return f"associate {name} | kind {cue} | {how} | line total {amt} | signature {mark}"
    if style == 1:
        return f"Recorded {how} under {cue} for {name}. Line total {amt}. {mark}."
    if style == 2:
        return f"signature {mark} | line total {amt} | kind {cue} | {how} | associate {name}"
    if style == 3:
        return f"{name} logged {cue} at {how}. The line total is {amt}. Status: {mark}."
    if style == 4:
        return f"Export row: line total {amt} for {name}; signature {mark}; kind {cue}; {how}."
    if style == 5:
        return "\n".join([
            f"Associate {name}",
            f"Kind {cue}",
            f"How many {how}",
            f"Line total {amt}",
            f"Status {mark}",
        ])
    if style == 6:
        return f"{cue} by {name} happened {how} and the line total is {amt}, with this note: {mark}."
    if style == 7:
        return f"{how} | associate {name} | line total {amt} | signature {mark} | kind {cue}"
    if style == 8:
        return f"For {name}, the {cue} line shows {how} and a line total of {amt}. {mark}."
    return f"{mark} is the signature note for {name} on {cue}, {how}, line total {amt}."


def one_drawer(style, row):
    reg = row["register"]
    exp = pretty(row["expected_cash"])
    got = pretty(row["counted_cash"])
    if style == 0:
        return f"{reg} | POS expected {exp} | counted cash {got}"
    if style == 1:
        return f"Counted cash {got} on {reg}. POS expected {exp}."
    if style == 2:
        return f"POS expected {exp} versus counted cash {got} at {reg}."
    if style == 3:
        return f"{reg}: counted cash {got}; POS expected {exp}."
    if style == 4:
        return f"System figure {exp} for {reg}, with counted cash {got}."
    if style == 5:
        return "\n".join([
            f"Counted cash {got}",
            f"POS expected {exp}",
            f"Register label {reg}",
        ])
    if style == 6:
        return f"At {reg}, POS expected {exp} and counted cash came to {got}."
    if style == 7:
        return f"{got} was counted at {reg} against POS expected {exp}."
    if style == 8:
        return f"Drawer {reg} lists POS expected {exp} and counted cash {got}."
    return f"POS expected {exp} | counted cash {got} | {reg}"


def cap_lines(style, facts):
    lines = []
    for key in LIMIT_ORDERS[style]:
        lines.append(CAP_RULES[style].format(cue=TYPE_CUES[key], n=facts["count_limits"][key]))
    return "\n".join(lines)


def guidelines(style, facts):
    tol = pretty(facts["cash_tolerance"])
    esc = pretty(facts["cash_escalation"])
    appr = pretty(facts["approval_threshold"])
    rules = {
        "tol": TOL_RULES[style].format(tol=tol),
        "esc": ESC_RULES[style].format(esc=esc),
        "appr": APPR_RULES[style].format(appr=appr),
    }
    lines = [
        GUIDE_TITLES[style],
        ABS_RULES[style],
        rules[RULE_ORDER[style][0]],
        rules[RULE_ORDER[style][1]],
        rules[RULE_ORDER[style][2]],
        GAP_RULES[style],
        APPR_EDGES[style],
        COUNT_EDGES[style],
        "Associate caps for the shift:",
        cap_lines(style, facts),
        BOOKS[style],
    ]
    return "\n".join(lines)


def exceptions_block(style, facts):
    lines = [EXC_TITLES[style], EXC_INTROS[style], LEGENDS[style]]
    for row in facts["exceptions"]:
        lines.append(one_exc(style, row))
    return "\n".join(lines)


def drawers_block(style, facts):
    lines = [DRAW_TITLES[style], DRAW_INTROS[style]]
    for row in facts["drawers"]:
        lines.append(one_drawer(style, row))
    return "\n".join(lines)


def date_text(style, meta):
    month = meta["month"]
    day = meta["day"]
    year = meta["year"]
    if style % 3 == 0:
        return f"{month} {day}, {year}"
    if style % 3 == 1:
        return f"{day} {month} {year}"
    month_no = MONTHS.index(month) + 1
    return f"{year}-{month_no:02d}-{day:02d}"


def header(style, meta):
    place = meta["store"] + " in " + meta["town"]
    crew = (
        "The " + meta["shift"] + " crew at " + place
        + " left this packet with the deposit."
    )
    if style % 3 == 0:
        lines = [meta["title"], place, crew, meta["ask"]]
    elif style % 3 == 1:
        lines = [meta["title"], meta["ask"], crew]
    else:
        lines = [crew, meta["title"], meta["ask"]]
    return "\n".join(lines)


def footer(style, meta):
    return "\n".join([
        "Prepared by " + meta["supervisor"] + " at " + meta["store"] + " in " + meta["town"] + ".",
        "Shift on the packet: " + meta["shift"] + ".",
        "Deposit seal color " + meta["seal"] + ".",
        "Business date " + date_text(style, meta) + " for this packet.",
        "Store number " + str(meta["store_no"]) + " on the door.",
    ])


def render(style, facts, meta):
    blocks = {
        "guide": guidelines(style, facts),
        "exc": exceptions_block(style, facts),
        "draw": drawers_block(style, facts),
    }
    parts = [header(style, meta)]
    for name in SECTION_ORDER[style]:
        parts.append(blocks[name])
    parts.append(footer(style, meta))
    return "\n\n".join(parts) + "\n"


def facts_ok(facts):
    for key in ("cash_tolerance", "cash_escalation", "approval_threshold"):
        if not isinstance(facts[key], float):
            return False
    limits = facts["count_limits"]
    if list(limits) != ["void", "refund", "discount_override", "no_sale"]:
        return False
    for value in limits.values():
        if isinstance(value, bool) or not isinstance(value, int):
            return False
    if not facts["exceptions"] or not facts["drawers"]:
        return False
    for row in facts["exceptions"]:
        if list(row) != ["associate", "exception_type", "count", "total_amount", "approved"]:
            return False
        if row["exception_type"] not in TYPE_CUES or row["approved"] not in APPROVAL_CUES:
            return False
        if not row["associate"].strip():
            return False
        if isinstance(row["count"], bool) or not isinstance(row["count"], int):
            return False
        if row["count"] < 1 or not isinstance(row["total_amount"], float):
            return False
    seen_reg = set()
    for row in facts["drawers"]:
        if list(row) != ["register", "expected_cash", "counted_cash"]:
            return False
        if not row["register"].strip() or row["register"] in seen_reg:
            return False
        seen_reg.add(row["register"])
        if not isinstance(row["expected_cash"], float) or not isinstance(row["counted_cash"], float):
            return False
        if row["expected_cash"] < 0 or row["counted_cash"] < 0:
            return False
    return True


def verify(text, facts):
    banned = [
        "cash_tolerance", "cash_escalation", "approval_threshold", "count_limits",
        "exception_type", "total_amount", "expected_cash", "counted_cash",
        "discount_override", "no_sale", "sample_no",
    ]
    for word in banned:
        if word in text:
            return word
    for phrase in (
        "within tolerance",
        "or smaller",
        "manager's signature",
        "above",
        "exception report",
        "cash discrepanc",
        "adherence",
        "guideline",
    ):
        if phrase not in text.lower() and phrase not in text:
            return phrase
    if "escalat" not in text.lower():
        return "escalate"
    if "loss prevention manager" not in text.lower():
        return "lp manager"
    for value in (
        facts["cash_tolerance"],
        facts["cash_escalation"],
        facts["approval_threshold"],
    ):
        if not has_number(text, value):
            return "num " + json.dumps(value)
    for value in facts["count_limits"].values():
        if not has_number(text, value):
            return "limit " + str(value)
    for row in facts["exceptions"]:
        if not has_phrase(text, row["associate"]):
            return "name"
        if not has_phrase(text, TYPE_CUES[row["exception_type"]]):
            return "cue"
        if not has_phrase(text, APPROVAL_CUES[row["approved"]]):
            return "appr"
        if not has_number(text, row["count"]):
            return "count"
        if not has_number(text, row["total_amount"]):
            return "amt"
    for row in facts["drawers"]:
        if not has_phrase(text, row["register"]):
            return "reg " + row["register"]
        if not has_number(text, row["expected_cash"]) or not has_number(text, row["counted_cash"]):
            return "drawer num"
    for cue in TYPE_CUES.values():
        if not has_phrase(text, cue):
            return "cap " + cue
    if len(text.split()) < 80:
        return "short"
    return ""


def wording(text):
    chars = []
    prev_digit = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                chars.append("0")
            prev_digit = True
        else:
            prev_digit = False
            chars.append(ch)
    return " ".join("".join(chars).split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    rows = []
    seen_id = set()
    seen_in = set()
    word_counts = {}
    types = set()
    approvals = set()
    for index in range(args.per_task):
        facts, meta = build(args.seed, index)
        if not facts_ok(facts):
            sys.exit("facts")
        text = render(index % 10, facts, meta)
        problem = verify(text, facts)
        if problem:
            sys.exit(problem)
        row_id = f"v-t68-{index:02d}"
        folded = " ".join(text.lower().split())
        word = wording(text)
        if row_id in seen_id or folded in seen_in:
            sys.exit("duplicate")
        seen_id.add(row_id)
        seen_in.add(folded)
        word_counts[word] = word_counts.get(word, 0) + 1
        for exc in facts["exceptions"]:
            types.add(exc["exception_type"])
            approvals.add(exc["approved"])
        rows.append({
            "id": row_id,
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    if args.per_task >= 2:
        if max(word_counts.values()) * 2 > args.per_task:
            sys.exit("wording")
        if len(types) < 2 or len(approvals) < 2:
            sys.exit("enums")
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
