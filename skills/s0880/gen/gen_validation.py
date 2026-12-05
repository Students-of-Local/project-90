#!/usr/bin/env python3
"""Blind validation cases for maintaining prisoner identification and charge records."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 880

SEV_CUES = {
    "felony": ["felony", "F-class"],
    "misdemeanor": ["misdemeanor", "M-class"],
    "infraction": ["infraction", "citation only"],
}
STA_CUES = {
    "pending": ["pending", "awaiting"],
    "arraigned": ["arraigned", "arraignment held"],
    "dismissed": ["dismissed", "nolle prosequi"],
}
SEVERITIES = ["felony", "misdemeanor", "infraction"]
STATUSES = ["pending", "arraigned", "dismissed"]

FELONY = [
    ("PC 459", "burglary, second degree"),
    ("PC 211", "robbery"),
    ("PC 245", "assault with a deadly weapon"),
    ("PC 273.5", "corporal injury to a cohabitant"),
    ("PC 487", "grand theft"),
    ("PC 422", "criminal threats"),
    ("HS 11350", "possession of a narcotic"),
    ("HS 11377", "possession of a controlled substance"),
]
MISD = [
    ("PC 484", "petty theft"),
    ("PC 242", "battery"),
    ("PC 594", "vandalism"),
    ("PC 602", "trespass"),
    ("PC 415", "disturbing the peace"),
    ("PC 148", "resisting arrest"),
    ("PC 166", "contempt of court"),
    ("PC 537", "defrauding an innkeeper"),
    ("VC 23152", "driving under the influence"),
    ("VC 20002", "hit and run with property damage"),
    ("VC 23103", "reckless driving"),
    ("HS 11364", "possession of drug paraphernalia"),
]
INF = [
    ("VC 27315", "seat belt not worn"),
    ("VC 4000", "expired registration"),
    ("VC 21955", "jaywalking"),
    ("VC 23111", "littering from a vehicle"),
    ("VC 5200", "missing license plate"),
    ("Ord 8.20", "noise after quiet hours"),
    ("Ord 6.04", "dog off leash in a park"),
    ("Ord 9.12", "smoking at a bus stop"),
]
BUCKET = {"felony": FELONY, "misdemeanor": MISD, "infraction": INF}

FACILITIES = [
    "Harbor Point Jail",
    "Red Cedar Detention Center",
    "Millford County Jail",
    "Eastgate Detention Center",
    "Quarry Road Jail",
    "North Bend Detention Center",
    "Clearwater County Jail",
    "Iron Ridge Detention Center",
    "Sable Creek Jail",
    "Westfield Detention Center",
    "Pine Barrens Jail",
    "Lakeshore Detention Center",
]
LAST = [
    "Calder", "Pell", "Varga", "Ibarra", "Quinn", "Hale", "Brooks", "Ellison",
    "Duarte", "Kessler", "Navarro", "Lang", "Petrova", "Hollis", "Ramsey",
    "Tate", "Bowen", "Serrano", "Whitaker", "Dalton", "Okuda", "Fenwick",
]
FIRST = [
    "Alma", "Marcus", "Elena", "Owen", "Ruth", "Seth", "Lila", "Grant",
    "Irene", "Paul", "Tess", "Andre", "Colin", "Nadia", "Helen", "Rita",
    "Clark", "Willa", "Noel", "Damon", "Vera", "Hugh", "Lois", "Cecil",
]
MIDDLE = [
    "Delphine", "James", "Marisol", "Ray", "Cole", "Anne", "Luis", "Jean",
    "Blair", "Scott", "Nina", "Karl",
]
STAFF = [
    "Okada", "Voss", "Brennan", "Solano", "Merkle", "Adelman", "Crowe",
    "Nandak", "Ivers", "Keene", "Harlow", "Frost", "Shah", "Bonner",
    "Ibanez", "Trejo", "Padilla", "Ng", "Estes", "Dwyer",
]
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
WATCHES = ["morning watch", "day watch", "evening watch", "night watch"]
HOUSING = ["pod A", "pod B", "pod C", "pod D"]
AGENCIES = ["foot patrol", "mounted patrol", "warrant crew", "city patrol"]
COURTS = ["Courtroom B", "Courtroom C", "Courtroom D", "Courtroom F"]
MARKERS = [
    "Daily holding blotter",
    "INMATE JACKET FACE SHEET",
    "MEMORANDUM FOR THE JACKET",
    "IDENTIFICATION CARD FILE COPY",
    "CHARGE DOCKET MAINTAINED",
    "INTAKE WORKSHEET FOR BOOKING",
    "CORRECTION LOG ENTRY",
    "RETURN FROM COURT TO CUSTODY",
    "JMS LEDGER STRIP",
    "PROPERTY RECEIPT AND COUNT SHEET",
]
HEADS = [
    ["Count one", "Count two", "Count three", "Count four"],
    ["Charge A", "Charge B", "Charge C", "Charge D"],
    ["Item one", "Item two", "Item three", "Item four"],
    ["Entry one", "Entry two", "Entry three", "Entry four"],
    ["Line one", "Line two", "Line three", "Line four"],
    ["Row one", "Row two", "Row three", "Row four"],
    ["Fix one", "Fix two", "Fix three", "Fix four"],
    ["Return one", "Return two", "Return three", "Return four"],
    ["Strip one", "Strip two", "Strip three", "Strip four"],
    ["Bag sheet one", "Bag sheet two", "Bag sheet three", "Bag sheet four"],
]
FORCED = {
    (0, 0): ("PC 459", "burglary, second degree", "felony"),
    (0, 1): ("Ord 8.20", "noise after quiet hours", "infraction"),
    (2, 0): ("PC 273.5", "corporal injury to a cohabitant", "felony"),
}


def die(code):
    sys.stderr.write("check failed: " + code + "\n")
    sys.exit(1)


class Stream:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def digest(self):
        seed, n = self.seed, self.n
        raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return raw

    def randint(self, lo, hi):
        span = hi - lo + 1
        value = int.from_bytes(self.digest(), "big")
        return lo + (value % span)


def stated(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    size = len(phrase)
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = at == 0 or not text[at - 1].isalnum()
        after_at = at + size
        after = after_at == len(text) or not text[after_at].isalnum()
        if before and after:
            return True
        start = at + 1


def stated_ci(text, phrase):
    return stated(text.lower(), phrase.lower())


def bounded_count(text, phrase):
    count = 0
    start = 0
    size = len(phrase)
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return count
        before = at == 0 or not text[at - 1].isalnum()
        after_at = at + size
        after = after_at == len(text) or not text[after_at].isalnum()
        if before and after:
            count += 1
        start = at + 1


def input_template(text):
    folded = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            folded.append("0")
        else:
            folded.append(text[i])
            i += 1
    raw = "".join(folded)
    out = []
    i = 0
    while i < len(raw):
        if raw[i].isspace():
            out.append(" ")
            while i < len(raw) and raw[i].isspace():
                i += 1
        else:
            out.append(raw[i])
            i += 1
    return "".join(out)


def normalized(text):
    return " ".join(text.split()).lower()


def shuffle(st, items):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j = st.randint(0, i)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def cycle(st, items, count):
    pool = []
    while len(pool) < count:
        pool.extend(shuffle(st, items))
    return pool[:count]


def tokens(text):
    return text.replace(",", " ").split()


def audit_bank():
    seen = []
    for group in (FELONY, MISD, INF):
        for statute, desc in group:
            if not statute.strip() or not desc.strip():
                die("bank")
            if statute in desc or desc in statute:
                die("bank")
            for bad in ("|", "/", ";", "=", "\t", "\n", '"', "--"):
                if bad in statute or bad in desc:
                    die("bank")
            seen.append((statute, desc))
    statutes = [pair[0] for pair in seen]
    descs = [pair[1] for pair in seen]
    if len(statutes) != len(set(statutes)) or len(descs) != len(set(descs)):
        die("bank")
    for left in statutes:
        for right in statutes:
            if left != right and stated(right, left):
                die("bank")
    for left in descs:
        for right in descs:
            if left != right and stated(right, left):
                die("bank")
        for cue_map in (SEV_CUES, STA_CUES):
            for phrases in cue_map.values():
                for cue in phrases:
                    if stated_ci(left, cue) or stated_ci(statutes[descs.index(left)], cue):
                        die("bank")
    fac_tokens = set()
    for facility in FACILITIES:
        if not (stated(facility, "Jail") or stated(facility, "Detention Center")):
            die("bank")
        fac_tokens.update(facility.split())
    pools = LAST + FIRST + MIDDLE + STAFF
    if len(pools) != len(set(pools)):
        die("bank")
    for name in pools:
        if name in fac_tokens or not name.isalpha():
            die("bank")
    for statute, desc, sev in FORCED.values():
        if (statute, desc) not in BUCKET[sev]:
            die("bank")
    if len(MARKERS) != len(set(MARKERS)) or len(HEADS) != 10:
        die("bank")


def fmt0(s, d, g, p):
    return f"Section {s} | Offense {d} | Grade {g} | Posture {p}"


def fmt1(s, d, g, p):
    return f"Wording: {d} / Code: {s} / Standing: {p} / Level: {g}"


def fmt2(s, d, g, p):
    return f"Standing {p}; level {g}; code {s}; wording {d}"


def fmt3(s, d, g, p):
    return f"Code {s}\nCharge wording {d}\nLevel {g}\nStanding {p}"


def fmt4(s, d, g, p):
    return f"[{p}] ({g}) {d} -- {s}"


def fmt5(s, d, g, p):
    return f"code={s} | wording={d} | level={g} | standing={p}"


def fmt6(s, d, g, p):
    return f"Corrected code {s}; corrected wording {d}; corrected level {g}; corrected standing {p}"


def fmt7(s, d, g, p):
    return f"Posture={p} | Grade={g} | Statute={s} | Description={d}"


def fmt8(s, d, g, p):
    return f"{s}\t{d}\t{g}\t{p}"


def fmt9(s, d, g, p):
    return f"Count text \"{d}\" under section {s}; level {g}; standing {p}"


FORMATS = [fmt0, fmt1, fmt2, fmt3, fmt4, fmt5, fmt6, fmt7, fmt8, fmt9]


def format_charge(style, ch):
    return FORMATS[style](ch["statute"], ch["description"], ch["sev_cue"], ch["sta_cue"])


def charge_section(style, charges):
    parts = []
    for i, ch in enumerate(charges):
        parts.append(HEADS[style][i])
        parts.append(format_charge(style, ch))
        parts.append("")
    return "\n".join(parts).rstrip()


def render0(ctx):
    section = charge_section(0, ctx["charges"])
    lines = [
        "HOLDING WATCH DESK",
        "Daily holding blotter",
        f"{ctx['watch']}, typed by {ctx['clerk']} on {ctx['written']}",
        "",
        "This blotter page is the maintained record of the prisoner's identification and of the charges posted with it.",
        "Brought in by " + ctx["agency"] + ". Housing assigned: " + ctx["housing"] + ".",
        "Alias line left blank. Property bin empty.",
        "",
        "Facility",
        ctx["facility"],
        "",
        "Identification",
        "Booking number: " + ctx["booking"],
        "Name: " + ctx["name"],
        "Date of birth: " + ctx["dob"],
        "",
        "Charge register",
        section,
        "",
        "End of blotter entry. Re-file the page in the day book.",
    ]
    return "\n".join(lines)


def render1(ctx):
    section = charge_section(1, ctx["charges"])
    lines = [
        "INMATE JACKET FACE SHEET",
        "Records room, typed " + ctx["written"],
        "",
        "Maintain the identification on this face sheet together with the charges listed under it.",
        "Photo envelope empty; the camera was down.",
        "Checked by " + ctx["sergeant"] + ". Typed by " + ctx["clerk"] + ".",
        "Heard in " + ctx["courtroom"] + " the same day; no separate minute slip was attached.",
        "",
        "Subject: " + ctx["name"],
        "DOB: " + ctx["dob"],
        "Place held: " + ctx["facility"],
        "",
        "Counts kept on the jacket",
        section,
        "",
        "Jacket booking number: " + ctx["booking"],
        "Return the face sheet to the jacket after both parts are entered.",
    ]
    return "\n".join(lines)


def render2(ctx):
    section = charge_section(2, ctx["charges"])
    lines = [
        "MEMORANDUM FOR THE JACKET",
        "To: Inmate records",
        "From: " + ctx["sergeant"],
        "Date: " + ctx["written"],
        "",
        "Enter this schedule so the jacket continues to maintain the prisoner's identification and the charges.",
        "Medical sheet was not in the folder. Do not open a second jacket.",
        "The arrest was made by " + ctx["agency"] + ".",
        "",
        "Held at " + ctx["facility"] + ".",
        "Full name, last name first: " + ctx["name"],
        "Date of birth: " + ctx["dob"],
        "Booking number: " + ctx["booking"],
        "",
        "Schedule of charges",
        section,
        "",
        "Distribution: file room and the shift office. Memo ends.",
    ]
    return "\n".join(lines)


def render3(ctx):
    section = charge_section(3, ctx["charges"])
    lines = [
        "IDENTIFICATION CARD FILE COPY",
        "Typed by " + ctx["clerk"] + " on " + ctx["written"] + ".",
        "",
        "The card is the identification record. The rider keeps the charges with that card.",
        "Right thumb print smeared; card kept anyway.",
        "",
        "Facility name: " + ctx["facility"],
        "Booking number: " + ctx["booking"],
        "Name: " + ctx["name"],
        "Date of birth: " + ctx["dob"],
        "",
        "CHARGE RIDER",
        "Staple the rider to the card. Columns on each entry are code, charge wording, level, and standing.",
        section,
        "",
        "Both sheets go back into the same jacket.",
    ]
    return "\n".join(lines)


def render4(ctx):
    section = charge_section(4, ctx["charges"])
    lines = [
        "CHARGE DOCKET MAINTAINED",
        "Opened by " + ctx["clerk"] + " on " + ctx["written"] + ".",
        "Facility of custody: " + ctx["facility"],
        "Housing at filing: " + ctx["housing"] + ".",
        "",
        "Charges are maintained on this docket, and the identification block is maintained in the same folder.",
        "A loose arrest paper was removed after typing.",
        "",
        section,
        "",
        "IDENTIFICATION BLOCK",
        "Prisoner name: " + ctx["name"],
        "DOB: " + ctx["dob"],
        "Booking number: " + ctx["booking"],
        "",
        "Folder returned to the rack after posting.",
    ]
    return "\n".join(lines)


def render5(ctx):
    section = charge_section(5, ctx["charges"])
    lines = [
        "INTAKE WORKSHEET FOR BOOKING",
        ctx["watch"] + ". Clerk " + ctx["clerk"] + ". Written " + ctx["written"] + ".",
        "",
        "File this worksheet as the identification record and as the charge record.",
        "Scar box left blank; the person declined.",
        "",
        "Q1. Facility where the person is held?",
        "A1. " + ctx["facility"],
        "Q2. Prisoner name, last name first, no title?",
        "A2. " + ctx["name"],
        "Q3. Date of birth?",
        "A3. " + ctx["dob"],
        "Q4. Booking number?",
        "A4. " + ctx["booking"],
        "Q5. Charges to record, one row each, as code, wording, level, and standing?",
        section,
        "",
        "Worksheet complete. Place it in the intake drawer.",
    ]
    return "\n".join(lines)


def render6(ctx):
    section = charge_section(6, ctx["charges"])
    lines = [
        "CORRECTION LOG ENTRY",
        "Records desk, " + ctx["written"],
        "Entered by " + ctx["clerk"] + ". Checked by " + ctx["sergeant"] + ".",
        "",
        "What was wrong: the jacket had no typed identification block, and the charges sat on scratch paper.",
        "What was done: the identification and the charges below were typed into the jacket so the record stays maintained.",
        "Pencil note erased before this typing.",
        "",
        "Holding facility: " + ctx["facility"],
        "Correct name: " + ctx["name"],
        "Correct date of birth: " + ctx["dob"],
        "Correct booking number: " + ctx["booking"],
        "",
        "Correct charge lines",
        section,
        "",
        "No other line was changed. Log closed.",
    ]
    return "\n".join(lines)


def render7(ctx):
    section = charge_section(7, ctx["charges"])
    lines = [
        "RETURN FROM COURT TO CUSTODY",
        "Receiving facility: " + ctx["facility"],
        ctx["watch"] + ". Received by " + ctx["clerk"] + " on " + ctx["written"] + ".",
        "Returned from " + ctx["courtroom"] + " with " + ctx["agency"] + ".",
        "",
        "Keep the identification as printed on this return, and keep the charges as printed under it.",
        "Bond line skipped; the figures were unreadable. Do not copy the arrest paper over this return.",
        "",
        "Name on the return: " + ctx["name"],
        "Date of birth on the return: " + ctx["dob"],
        "Booking number on the return: " + ctx["booking"],
        "",
        "Charges on the return",
        section,
        "",
        "This return is the records copy. Floor assignment is separate.",
    ]
    return "\n".join(lines)


def render8(ctx):
    section = charge_section(8, ctx["charges"])
    lines = [
        "JMS LEDGER STRIP",
        "Prepared by " + ctx["clerk"] + " on " + ctx["written"] + ".",
        "",
        "Post this strip so the file maintains the identification and the charges for the booking.",
        "Field key: FACILITY is the holding place; NAME is last name first; DOB is the date of birth; BOOKING is the booking number.",
        "Charge key: each strip row is code, then wording, then level, then standing, separated by a tab.",
        "One blank row on the tape was skipped.",
        "",
        "FACILITY\t" + ctx["facility"],
        "NAME\t" + ctx["name"],
        "DOB\t" + ctx["dob"],
        "BOOKING\t" + ctx["booking"],
        "",
        section,
        "",
        "End of strip. Cover note stays in front of the tape.",
    ]
    return "\n".join(lines)


def render9(ctx):
    section = charge_section(9, ctx["charges"])
    lines = [
        "PROPERTY RECEIPT AND COUNT SHEET",
        "Records desk at " + ctx["facility"] + ".",
        "Received by " + ctx["clerk"] + " on " + ctx["written"] + ".",
        "Housing noted as " + ctx["housing"] + ".",
        "",
        "The receipt keeps the prisoner's identification, and the count sheet keeps the charges.",
        "Shoes bagged. No cash was taken. The person signed with an X.",
        "",
        "Prisoner: " + ctx["name"],
        "Date of birth: " + ctx["dob"],
        "Booking number: " + ctx["booking"],
        "",
        "Count sheet",
        section,
        "",
        "Packet closed and filed with the jacket.",
    ]
    return "\n".join(lines)


RENDERERS = [render0, render1, render2, render3, render4, render5, render6, render7, render8, render9]


def digits(st, width):
    chars = []
    for _ in range(width):
        chars.append(str(st.randint(0, 9)))
    if set(chars) == {"0"}:
        chars[0] = str(st.randint(1, 9))
    return "".join(chars)


def make_booking(st, index, used):
    kind = index % 10
    width = (7, 6, 5, 8, 7, 6, 7, 6, 7, 8)[kind]
    for _ in range(12):
        body = digits(st, width)
        if kind == 0:
            booking = "BK-" + body
        elif kind == 1:
            booking = "JMS-" + body
        elif kind == 2:
            booking = "INM-" + body
        elif kind == 3:
            booking = "HLD-" + body
        elif kind == 4:
            booking = "WF-" + body
        elif kind == 5:
            booking = "BK" + LETTERS[st.randint(0, len(LETTERS) - 1)] + "-" + body
        elif kind == 6:
            booking = "C" + digits(st, 2) + "-" + body
        elif kind == 7:
            booking = "DET-" + body
        elif kind == 8:
            booking = "FILE-" + body
        else:
            booking = "BKG-" + body
        if booking not in used:
            used.add(booking)
            return booking
    die("booking")


def make_dob(st):
    year = st.randint(1956, 2003)
    month = st.randint(1, 12)
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        last = 29 if leap else 28
    elif month in (4, 6, 9, 11):
        last = 30
    else:
        last = 31
    day = st.randint(1, last)
    return f"{month:02d}/{day:02d}/{year:04d}"


def take_charge(st, severity, used):
    options = [item for item in BUCKET[severity] if item[0] not in used]
    if not options:
        die("bucket")
    return options[st.randint(0, len(options) - 1)]


def build_charges(st, index, cue_flip, count):
    plan = ["felony" if index % 2 == 0 else "misdemeanor"]
    if index % 3 == 0:
        plan.append("infraction")
    while len(plan) < count:
        plan.append(SEVERITIES[(index + len(plan)) % 3])
    used = set()
    charges = []
    for j, severity in enumerate(plan):
        forced = FORCED.get((index, j))
        if forced is not None and forced[2] == severity and forced[0] not in used:
            statute, desc = forced[0], forced[1]
        else:
            statute, desc = take_charge(st, severity, used)
        used.add(statute)
        status = STATUSES[(index * 2 + j) % 3]
        charges.append({
            "statute": statute,
            "description": desc,
            "severity": severity,
            "status": status,
            "sev_cue": SEV_CUES[severity][(index + j + cue_flip) % 2],
            "sta_cue": STA_CUES[status][(index + j + cue_flip) % 2],
        })
    return shuffle(st, charges)


def audit_case(style, ctx, text):
    charges = ctx["charges"]
    section = charge_section(style, charges)
    if text.count(section) != 1:
        die("section")
    rest = text.replace(section, "\n", 1)
    for fact in (ctx["booking"], ctx["name"], ctx["dob"], ctx["facility"]):
        if bounded_count(text, fact) != 1 or not stated(rest, fact):
            die("id-fact")
        if stated(section, fact):
            die("id-in-charges")
    for ch in charges:
        block = format_charge(style, ch)
        if block not in section:
            die("block")
        for fact in (ch["statute"], ch["description"], ch["sev_cue"], ch["sta_cue"]):
            if not stated(block, fact):
                die("block-fact")
        if bounded_count(text, ch["statute"]) != 1 or bounded_count(text, ch["description"]) != 1:
            die("charge-count")
        own = {ch["sev_cue"].lower(), ch["sta_cue"].lower()}
        for cue_map in (SEV_CUES, STA_CUES):
            for phrases in cue_map.values():
                for cue in phrases:
                    if stated_ci(block, cue) and cue.lower() not in own:
                        die("block-cue")
    for cue_map in (SEV_CUES, STA_CUES):
        for phrases in cue_map.values():
            for cue in phrases:
                if stated_ci(rest, cue):
                    die("prose-cue")
    hits = [marker for marker in MARKERS if marker in text]
    if hits != [MARKERS[style]]:
        die("marker")
    if not text.isascii():
        die("ascii")


def build_rows(seed, per_task):
    if not 1 <= per_task <= 22:
        die("range")
    audit_bank()
    st = Stream(seed)
    facilities = cycle(st, FACILITIES, per_task)
    layouts = cycle(st, list(range(10)), per_task)
    lasts = cycle(st, LAST, per_task)
    firsts = cycle(st, FIRST, per_task)
    middles = cycle(st, MIDDLE, per_task)
    staff = cycle(st, STAFF, per_task + 5)
    middle_flip = st.randint(0, 1)
    count_phase = st.randint(0, 2)
    cue_flip = st.randint(0, 1)
    used_bookings = set()
    used_names = set()
    rows = []
    for index in range(per_task):
        count = 2 + ((index + count_phase) % 3)
        charges = build_charges(st, index, cue_flip, count)
        style = layouts[index]
        last = lasts[index]
        first = firsts[index]
        mid = middles[index]
        if (index + middle_flip) % 2 == 1 and mid not in (last, first):
            name = f"{last}, {first} {mid}"
        else:
            name = f"{last}, {first}"
        if name in used_names:
            die("name")
        used_names.add(name)
        facility = facilities[index]
        if set(tokens(name)) & set(tokens(facility)):
            die("name")
        booking = make_booking(st, index, used_bookings)
        dob = make_dob(st)
        written = f"{st.randint(1, 28)} {MONTHS[st.randint(0, 11)]} {st.randint(2024, 2026)}"
        ctx = {
            "facility": facility,
            "name": name,
            "dob": dob,
            "booking": booking,
            "charges": charges,
            "clerk": LETTERS[st.randint(0, len(LETTERS) - 1)] + ". " + staff[index],
            "sergeant": LETTERS[st.randint(0, len(LETTERS) - 1)] + ". " + staff[(index + 5) % len(staff)],
            "written": written,
            "watch": WATCHES[st.randint(0, 3)],
            "housing": HOUSING[st.randint(0, 3)],
            "agency": AGENCIES[st.randint(0, 3)],
            "courtroom": COURTS[st.randint(0, 3)],
        }
        text = RENDERERS[style](ctx)
        audit_case(style, ctx, text)
        facts = {
            "booking_number": booking,
            "prisoner_name": name,
            "date_of_birth": dob,
            "facility": facility,
            "charges": [
                {
                    "statute": ch["statute"],
                    "description": ch["description"],
                    "severity": ch["severity"],
                    "status": ch["status"],
                }
                for ch in charges
            ],
        }
        rows.append({
            "id": f"v-s0880-{index:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
            "style": style,
        })
    return rows


def audit_rows(rows):
    seen_ids = set()
    seen_norm = set()
    seen_tpl = {}
    severities = set()
    statuses = set()
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts", "style"}:
            die("keys")
        ident = row["id"]
        rest = ident[2:]
        if not (ident.startswith("v-") and 1 <= len(rest) <= 40 and all(c.isalnum() or c == "-" for c in rest)):
            die("id")
        if ident in seen_ids or type(row["sample_no"]) is not int or row["sample_no"] != SAMPLE_NO:
            die("id")
        seen_ids.add(ident)
        facts = row["facts"]
        if list(facts) != ["booking_number", "prisoner_name", "date_of_birth", "facility", "charges"]:
            die("facts")
        for key in ("booking_number", "prisoner_name", "date_of_birth", "facility"):
            if not isinstance(facts[key], str) or facts[key] != facts[key].strip() or not facts[key]:
                die("facts")
        if not isinstance(facts["charges"], list) or len(facts["charges"]) < 2:
            die("facts")
        for ch in facts["charges"]:
            if list(ch) != ["statute", "description", "severity", "status"]:
                die("facts")
            if ch["severity"] not in SEV_CUES or ch["status"] not in STA_CUES:
                die("facts")
            severities.add(ch["severity"])
            statuses.add(ch["status"])
        norm = normalized(row["input"])
        if norm in seen_norm:
            die("dup")
        seen_norm.add(norm)
        tpl = input_template(row["input"])
        seen_tpl[tpl] = seen_tpl.get(tpl, 0) + 1
        if ", " not in facts["prisoner_name"]:
            die("name")
        parts = facts["prisoner_name"].split(" ")
        if any(not part.replace(",", "").isalpha() for part in parts):
            die("name")
    if len(rows) >= 2 and (len(severities) < 2 or len(statuses) < 2):
        die("enum")
    if rows and max(seen_tpl.values()) > len(rows) // 2:
        die("variety")
    if len(rows) >= 3:
        lengths = {len(row["facts"]["charges"]) for row in rows}
        if len(lengths) < 2:
            die("variety")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args()
    rows = build_rows(args.seed, args.per_task)
    audit_rows(rows)
    for row in rows:
        out = {
            "id": row["id"],
            "sample_no": row["sample_no"],
            "input": row["input"],
            "facts": row["facts"],
        }
        sys.stdout.write(json.dumps(out, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
