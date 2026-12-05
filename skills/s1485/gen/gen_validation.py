# Blind validation cases for surface carrier compliance reviews.
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1485
NL = chr(10)
Q = chr(34)

DOC_CUES = {
    "operating_rules": ["operating rules", "operating procedures"],
    "qualification_guidelines": ["qualification guidelines", "qualification standards"],
    "training_testing_program": ["training program", "testing program", "training and testing"],
}

NATURAL = {
    "operating rules": "carrier operating rules",
    "operating procedures": "carrier operating procedures",
    "qualification guidelines": "employee qualification guidelines",
    "qualification standards": "employee qualification standards",
    "training program": "carrier training program",
    "testing program": "carrier testing program",
    "training and testing": "carrier training and testing programs",
}

YES_CUES = ["meets", "complies", "satisfies"]
NO_CUES = ["does not meet", "fails", "omits", "missing"]

CARRIERS = [
    "Harbor Supply Co",
    "Cedar Line Freight",
    "Red Mesa Transit",
    "Pine Hollow Railroad",
    "Lakeshore Motor Lines",
    "Westfield Municipal Bus",
    "Quarry Belt Railway",
    "Northwind Coach",
    "Iron Gate Short Line",
    "Sable County Transit",
    "Brightwater Ferry",
    "Elm Street Hauling",
]

CITIES = [
    "Millford",
    "Oak Crossing",
    "Red Bluff",
    "Plainfield",
    "West Harbor",
    "Cold Spring",
    "Maple Bend",
    "Dry Creek",
    "Fair Haven",
    "Stone Ridge",
]

FOLIOS = [
    "ash", "birch", "cedar", "dune", "maple", "fir",
    "glen", "heath", "ivy", "juniper", "kelp", "larch",
]

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

INSTRUMENTS = {
    "operating_rules": {
        "regulation": ["49 CFR 217.9", "49 CFR 218.35", "49 CFR 228.7"],
        "safety standard": ["APTA RT-S-OP-014", "AAR MSRP S-550"],
    },
    "qualification_guidelines": {
        "regulation": ["49 CFR 242.101", "49 CFR 391.11", "49 CFR 240.217"],
        "safety standard": ["APTA RT-HR-220", "AAR MSRP M-100"],
    },
    "training_testing_program": {
        "regulation": ["49 CFR 243.101", "49 CFR 240.123", "49 CFR 382.603"],
        "safety standard": ["NFPA 130 5.4.2", "APTA RT-TR-118"],
    },
}

TYPE_PLAN = {
    "operating_rules": [
        ("operating rules", "regulation"),
        ("operating rules", "safety standard"),
        ("operating procedures", "regulation"),
    ],
    "qualification_guidelines": [
        ("qualification guidelines", "regulation"),
        ("qualification guidelines", "safety standard"),
        ("qualification standards", "regulation"),
    ],
    "training_testing_program": [
        ("training and testing", "regulation"),
        ("training and testing", "safety standard"),
        ("training program", "regulation"),
    ],
}

TYPE_EXTRA = {
    "operating_rules": ("operating procedures", "safety standard"),
    "qualification_guidelines": ("qualification standards", "safety standard"),
    "training_testing_program": ("testing program", "safety standard"),
}

OR_POOL = [
    {
        "item_id": "OR-14",
        "requirement": "Undisturbed rest of 10 hours before a duty tour",
        "yes": "Undisturbed rest of 10 hours before a duty tour is set out in the hours chapter",
        "no": "Rest may be cut short when the extra board is thin",
    },
    {
        "item_id": "OR-22",
        "requirement": "Blue flag on the track before anyone works under the car",
        "yes": "Blue flag on the track before anyone works under the car is the yard practice",
        "no": "A radio call stands in place of a blue flag on yard tracks",
    },
    {
        "item_id": "OR-31",
        "requirement": "Speed held to 15 mph over a facing-point switch",
        "yes": "Speed held to 15 mph over a facing-point switch appears on the timetable card",
        "no": "Crews may take a facing-point switch at track speed",
    },
    {
        "item_id": "OR-08",
        "requirement": "Hand brakes applied on every car left standing",
        "yes": "Hand brakes applied on every car left standing is the tie-up step",
        "no": "Hand brakes are applied only on car 1 of a cut",
    },
    {
        "item_id": "OR-45",
        "requirement": "Horn sounded before a move in a passenger station, yard, or shop track",
        "yes": "Horn sounded before a move in a passenger station, yard, or shop track is listed for station tracks",
        "no": "Station moves rely on a bell alone",
    },
    {
        "item_id": "SP-6",
        "requirement": "Stop short of a dark signal and call the dispatcher",
        "yes": "Stop short of a dark signal and call the dispatcher is written for absolute signals",
        "no": "A dark signal may be passed at restricted speed with no call",
    },
]

QG_POOL = [
    {
        "item_id": "QG-03",
        "requirement": "Vision of 20/40 in each eye with or without lenses",
        "yes": "Vision of 20/40 in each eye with or without lenses is checked at hire and at each renewal",
        "no": "Vision is asked about on the form and is not measured",
    },
    {
        "item_id": "QG-11",
        "requirement": "Road evaluation on the assigned vehicle before solo dispatch",
        "yes": "Road evaluation on the assigned vehicle before solo dispatch is completed with a senior driver",
        "no": "Solo dispatch is allowed after a cab tour of the yard",
    },
    {
        "item_id": "QG-18",
        "requirement": "Medical card on file before dispatch on day 1 of the shift cycle",
        "yes": "Medical card on file before dispatch on day 1 of the shift cycle is verified by the clerk",
        "no": "Medical cards are collected at the annual picnic",
    },
    {
        "item_id": "QG-27",
        "requirement": "Knowledge of hazardous materials handling for the loads hauled",
        "yes": "Knowledge of hazardous materials handling for the loads hauled is confirmed from the driver file",
        "no": "Hazardous materials loads go out with no file check",
    },
    {
        "item_id": "EQ-4",
        "requirement": "Hearing able to detect a forced whisper at 5 feet",
        "yes": "Hearing able to detect a forced whisper at 5 feet is recorded on the exam sheet",
        "no": "Hearing is left unchecked once a license is on file",
    },
    {
        "item_id": "QG-40",
        "requirement": "Age of 21 years before driving a passenger vehicle",
        "yes": "Age of 21 years before driving a passenger vehicle is verified from the birth record",
        "no": "Passenger work is given at age 19 when staffing is short",
    },
]

TT_POOL = [
    {
        "item_id": "TT-01",
        "requirement": "Knowledge check every 12 months on air-brake handling",
        "yes": "Knowledge check every 12 months on air-brake handling is given on that interval",
        "no": "Air-brake handling is discussed only after an incident",
    },
    {
        "item_id": "TT-12",
        "requirement": "Refresher session after any preventable collision",
        "yes": "Refresher session after any preventable collision is scheduled within 30 days",
        "no": "A preventable collision is noted and no refresher is put on the calendar",
    },
    {
        "item_id": "TT-20",
        "requirement": "Supervised passenger evacuation drill 2 times each year",
        "yes": "Supervised passenger evacuation drill 2 times each year is on the drill calendar",
        "no": "Evacuation drills are held only when a supervisor has spare time",
    },
    {
        "item_id": "TT-07",
        "requirement": "Hands-on securement of a mobility device before revenue service",
        "yes": "Hands-on securement of a mobility device before revenue service is practiced on the shop coach",
        "no": "Securement of a mobility device is left to operator discretion",
    },
    {
        "item_id": "TT-33",
        "requirement": "Night-shift drill on door emergency release",
        "yes": "Night-shift drill on door emergency release is run for every night roster",
        "no": "Door emergency release is covered by a posted card only",
    },
    {
        "item_id": "TD-9",
        "requirement": "Score of 80 percent or higher on the air-system quiz",
        "yes": "Score of 80 percent or higher on the air-system quiz is the pass mark on the answer key",
        "no": "The air-system quiz is filed with no pass mark",
    },
]

POOLS = {
    "operating_rules": OR_POOL,
    "qualification_guidelines": QG_POOL,
    "training_testing_program": TT_POOL,
}

FRAME_PREFIX = {
    "memo": "The memorandum records that {id} ",
    "letter": "I record that {id} ",
    "schedule": "Examiner mark for {id}: ",
    "worksheet": "Worksheet result for {id} is that the line ",
    "email": "My note on {id}: ",
    "log": "Log result for {id}: ",
    "exhibit": "Examiner note on {id}: ",
    "bulletin": "Close of {id}: ",
    "checklist": "Box for {id}: ",
    "notes": "Room result on {id}: ",
}

SPECS = [
    ("memo", 1, "all_yes"),
    ("letter", 4, "all_no"),
    ("schedule", 2, "mixed"),
    ("worksheet", 3, "mixed"),
    ("email", 2, "mixed"),
    ("log", 1, "all_no"),
    ("exhibit", 3, "mixed"),
    ("bulletin", 2, "mixed"),
    ("checklist", 4, "mixed"),
    ("notes", 3, "mixed"),
]


def token(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def cue_frames(prefix):
    yes = [
        prefix + "meets the instrument.",
        prefix + "complies with the instrument.",
        prefix + "satisfies the instrument.",
    ]
    no = [
        prefix + "does not meet the instrument.",
        prefix + "fails the instrument.",
        prefix + "omits the mandated condition.",
        prefix + "is missing the mandated condition.",
    ]
    return yes, no


YES_FRAME = {}
NO_FRAME = {}
for _name, _prefix in FRAME_PREFIX.items():
    YES_FRAME[_name], NO_FRAME[_name] = cue_frames(_prefix)


def stated(text, fact):
    start = 0
    while True:
        i = text.find(fact, start)
        if i < 0:
            return False
        before_ok = i == 0 or not text[i - 1].isalnum()
        end = i + len(fact)
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            return True
        start = i + 1


def shuffle(seed, n, items):
    order = list(items)
    span = len(order) - 1
    while span > 0:
        j = token(seed, n + span)[0] % (span + 1)
        order[span], order[j] = order[j], order[span]
        span -= 1
    return order


def compliance_clause(kind, regulation):
    if kind == "regulation":
        target = "regulations"
    else:
        target = "safety standards"
    return "examined for compliance with " + target + ", measured here against " + regulation


def render_memo(b):
    lines = [
        "MEMORANDUM",
        "To: Vehicle Systems Desk, " + b["city"],
        "From: Surface Carrier Review",
        "Date: " + b["date"],
        "File: MH-" + b["folio"],
        "Subject: Pages submitted by " + b["carrier"],
        "",
        "The desk in " + b["city"] + " opened this jacket after the carrier filed its pages for a routine surface review. Staff read the filed pages against the cited instrument and wrote the mark beside each line.",
        b["carrier"] + " was " + b["clause"] + ".",
        "The pages on file are the " + b["natural"] + " kept for " + b["carrier"] + ".",
        "The hours chapter and the timetable card were read line by line.",
        "",
    ]
    for item in b["items"]:
        lines.append("Reference " + item["item_id"] + ".")
        lines.append("Instrument excerpt: " + Q + item["requirement"] + Q + ".")
        lines.append("Carrier excerpt: " + Q + item["carrier_practice"] + Q + ".")
        lines.append(item["finding"])
        lines.append("")
    return NL.join(lines).rstrip(NL)


def render_letter(b):
    lines = [
        "LETTER",
        "Surface Carrier Review",
        "410 Market Street",
        b["city"],
        "File MH-" + b["folio"],
        "",
        b["date"],
        "",
        "Records office",
        b["carrier"],
        "",
        "We opened your filing in " + b["city"] + " and compared each filed sentence with the cited instrument. The marks below follow the order of the pages.",
        "Your packet was " + b["clause"] + ".",
        "",
    ]
    for item in b["items"]:
        lines.append("Point " + item["item_id"] + ".")
        lines.append("You wrote: " + Q + item["carrier_practice"] + Q + ".")
        lines.append("The cited text requires: " + Q + item["requirement"] + Q + ".")
        lines.append(item["finding"])
        lines.append("")
    lines.append("The packet we read is the " + b["natural"] + " kept for " + b["carrier"] + ".")
    lines.append("Please file this letter with the jacket.")
    return NL.join(lines).rstrip(NL)


def render_schedule(b):
    lines = [
        "REGISTER",
        "File MH-" + b["folio"],
        "Office: " + b["city"],
        "Carrier name on the jacket: " + b["carrier"],
        "The jacket was " + b["clause"] + ".",
        "Class of pages: " + b["natural"],
        "Register opened in " + b["city"] + " for a scheduled carrier review. Each row sets the filed sentence beside the cited sentence.",
        "",
        "printed text | required text | examiner mark | tag",
    ]
    for item in b["items"]:
        lines.append(
            item["carrier_practice"] + " | " + item["requirement"] + " | " + item["finding"] + " | " + item["item_id"]
        )
    lines.append("")
    lines.append("End of register page.")
    return NL.join(lines).rstrip(NL)


def render_worksheet(b):
    lines = [
        "WORKSHEET",
        "File MH-" + b["folio"],
        "Office: " + b["city"],
        "Class under review: " + b["natural"],
        "Carrier on the jacket: " + b["carrier"],
        "Worksheet used in " + b["city"] + " when a jacket is checked page by page.",
        "The jacket was " + b["clause"] + ".",
        "",
    ]
    for item in b["items"]:
        lines.append(item["item_id"] + ".")
        lines.append(item["finding"])
        lines.append("From the cited text: " + Q + item["requirement"] + Q + ".")
        lines.append("From the carrier pages: " + Q + item["carrier_practice"] + Q + ".")
        lines.append("")
    lines.append("Worksheet closed and returned to the jacket.")
    return NL.join(lines).rstrip(NL)


def render_email(b):
    lines = [
        "MESSAGE",
        "From: desk@surface-review.example",
        "To: records@surface-review.example",
        "Subject: " + b["carrier"] + " folio " + b["folio"],
        "",
        "Sending this note to the file room in " + b["city"] + " so the review stays with the jacket.",
        "We " + b["clause"] + ".",
        "The attached pages are the " + b["natural"] + ".",
        "",
    ]
    labels = ["Passage A", "Passage B", "Passage C", "Passage D"]
    if len(b["items"]) > len(labels):
        raise SystemExit("too many passages")
    for label, item in zip(labels, b["items"]):
        lines.append(
            label + ", " + item["item_id"] + ": they wrote " + Q + item["carrier_practice"] + Q
            + ". The cited text requires " + Q + item["requirement"] + Q + ". " + item["finding"]
        )
    lines.append("")
    lines.append("Carrier named in the file: " + b["carrier"] + ".")
    return NL.join(lines).rstrip(NL)


def render_log(b):
    lines = [
        "LOGBOOK",
        "File MH-" + b["folio"],
        "Date: " + b["date"],
        "Hour " + str(b["hour"]),
        "Office: " + b["city"],
        "",
        "Logged in " + b["city"] + " during shift work on vehicle systems.",
        "Received a thin packet from " + b["carrier"] + ".",
        "Class of pages: " + b["natural"] + ".",
        "The packet was " + b["clause"] + ".",
        "",
    ]
    for item in b["items"]:
        lines.append("Entry " + item["item_id"] + ".")
        lines.append("Printed: " + Q + item["carrier_practice"] + Q + ".")
        lines.append("Required: " + Q + item["requirement"] + Q + ".")
        lines.append(item["finding"])
    return NL.join(lines).rstrip(NL)


def render_exhibit(b):
    lines = [
        "EXHIBIT",
        "Exhibit C",
        "File MH-" + b["folio"],
        "Date: " + b["date"],
        "Place: " + b["city"],
        "Matter: " + b["carrier"],
        "",
        "Prepared in " + b["city"] + " as an exhibit for a compliance conference.",
        "This exhibit is the " + b["natural"] + ".",
        "It was " + b["clause"] + ".",
        "",
    ]
    for item in b["items"]:
        lines.append("Quoted from the carrier under " + item["item_id"] + ":")
        lines.append(item["carrier_practice"])
        lines.append("Quoted from the cited text under " + item["item_id"] + ":")
        lines.append(item["requirement"])
        lines.append(item["finding"])
        lines.append("")
    lines.append("End of exhibit for " + b["carrier"] + ".")
    return NL.join(lines).rstrip(NL)


def render_bulletin(b):
    lines = [
        "BULLETIN",
        "File MH-" + b["folio"],
        b["city"],
        b["carrier"],
        "",
        "Posted in " + b["city"] + " for the review staff after the pages were read.",
        "Staff read the " + b["natural"] + " and " + b["clause"] + ".",
        "",
    ]
    for item in b["items"]:
        lines.append("Block " + item["item_id"])
        lines.append("Printed line")
        lines.append(item["carrier_practice"])
        lines.append("Required line")
        lines.append(item["requirement"])
        lines.append(item["finding"])
        lines.append("")
    lines.append("End of bulletin.")
    return NL.join(lines).rstrip(NL)


def render_checklist(b):
    lines = [
        "CHECKLIST",
        "File MH-" + b["folio"],
        "Office: " + b["city"],
        "Completed in " + b["city"] + " while the jacket was on the review table.",
        "[x] Carrier listed as " + b["carrier"],
        "[x] Pages classed as " + b["natural"],
        "[x] Jacket was " + b["clause"] + ".",
        "",
    ]
    for item in b["items"]:
        lines.append("Item " + item["item_id"])
        lines.append("[x] Required: " + item["requirement"])
        lines.append("[x] Printed: " + item["carrier_practice"])
        lines.append("[x] " + item["finding"])
        lines.append("")
    lines.append("Checklist returned to the jacket.")
    return NL.join(lines).rstrip(NL)


def render_notes(b):
    lines = [
        "CONFERENCE",
        "File MH-" + b["folio"],
        "Place: " + b["city"],
        "Taken in " + b["city"] + " during a conference on the jacket.",
        "Present on the record: " + b["carrier"],
        "Topic: the " + b["natural"],
        "The jacket was " + b["clause"] + ".",
        "The room began with the closing item and moved backward.",
        "",
    ]
    for item in b["items"]:
        lines.append(
            "Turn " + item["item_id"] + ". " + item["finding"]
            + " Printed wording was " + Q + item["carrier_practice"] + Q
            + ". Required wording was " + Q + item["requirement"] + Q + "."
        )
    lines.append("")
    lines.append("Notes closed.")
    return NL.join(lines).rstrip(NL)


RENDERERS = {
    "memo": render_memo,
    "letter": render_letter,
    "schedule": render_schedule,
    "worksheet": render_worksheet,
    "email": render_email,
    "log": render_log,
    "exhibit": render_exhibit,
    "bulletin": render_bulletin,
    "checklist": render_checklist,
    "notes": render_notes,
}


def pool_clean():
    banned = [phrase for phrases in DOC_CUES.values() for phrase in phrases]
    banned.extend(YES_CUES)
    banned.extend(NO_CUES)
    for pool in POOLS.values():
        seen = set()
        for src in pool:
            if src["item_id"] in seen:
                raise SystemExit("duplicate item id")
            seen.add(src["item_id"])
            for key in ("item_id", "requirement", "yes", "no"):
                value = src[key]
                if value.strip() != value or not value.strip():
                    raise SystemExit("blank pool field")
                low = value.lower()
                for cue in banned:
                    if cue in low:
                        raise SystemExit("pool cue collision")
            if not src["yes"].startswith(src["requirement"] + " "):
                raise SystemExit("yes practice dropped requirement")
            if src["requirement"] in src["no"]:
                raise SystemExit("no practice repeats requirement")


def build_rows(seed, n):
    pool_clean()
    specs = shuffle(seed, 1000, SPECS)
    pad = 0
    while len(specs) < n:
        specs.extend(shuffle(seed, 1100 + pad, SPECS))
        pad += 50
    specs = specs[:n]
    types = ["operating_rules", "qualification_guidelines", "training_testing_program"]
    rot = token(seed, 2)[0] % 3
    carrier_base = token(seed, 1)[0]
    city_base = token(seed, 3)[0]
    folio_base = token(seed, 4)[0]
    plan_start = token(seed, 5)[0] % 3
    inst_shift = token(seed, 6)[0]
    yes_i = token(seed, 7)[0]
    no_i = token(seed, 8)[0]
    seen = {}
    used = {}
    rows = []
    for i, (name, count, mode) in enumerate(specs):
        doc_type = types[(rot + i) % 3]
        occ = seen.get(doc_type, 0)
        seen[doc_type] = occ + 1
        if occ < 3:
            cue, kind = TYPE_PLAN[doc_type][(plan_start + occ) % 3]
        else:
            cue, kind = TYPE_EXTRA[doc_type]
        natural = NATURAL[cue]
        inst_key = (doc_type, kind)
        kcount = used.get(inst_key, 0)
        used[inst_key] = kcount + 1
        pool = INSTRUMENTS[doc_type][kind]
        regulation = pool[(inst_shift + kcount) % len(pool)]
        carrier = CARRIERS[(carrier_base + i) % len(CARRIERS)]
        city = CITIES[(city_base + i) % len(CITIES)]
        folio = FOLIOS[(folio_base + i) % len(FOLIOS)]
        day = token(seed, 3000 + i)[0] % 28 + 1
        month = MONTHS[token(seed, 4000 + i)[0] % 12]
        year = 2024 + token(seed, 5000 + i)[0] % 3
        date = str(day) + " " + month + " " + str(year)
        hour = token(seed, 6000 + i)[0] % 24
        picked = shuffle(seed, 20000 + i * 100, POOLS[doc_type])[:count]
        meets = []
        if mode == "all_yes":
            meets = ["yes"] * count
        elif mode == "all_no":
            meets = ["no"] * count
        else:
            j = 0
            while j < count:
                bit = token(seed, 30000 + i * 100 + j)[0] % 2
                if bit == 0:
                    meets.append("yes")
                else:
                    meets.append("no")
                j += 1
            if len(set(meets)) < 2:
                if meets[0] == "yes":
                    meets[-1] = "no"
                else:
                    meets[-1] = "yes"
        items = []
        j = 0
        while j < count:
            src = picked[j]
            mark = meets[j]
            if mark == "yes":
                frame = YES_FRAME[name][yes_i % 3]
                yes_i += 1
                practice = src["yes"]
            else:
                frame = NO_FRAME[name][no_i % 4]
                no_i += 1
                practice = src["no"]
            items.append({
                "item_id": src["item_id"],
                "requirement": src["requirement"],
                "carrier_practice": practice,
                "meets_standard": mark,
                "finding": frame.replace("{id}", src["item_id"]),
            })
            j += 1
        if name == "notes":
            items = list(reversed(items))
        bundle = {
            "folio": folio,
            "date": date,
            "hour": hour,
            "city": city,
            "carrier": carrier,
            "natural": natural,
            "clause": compliance_clause(kind, regulation),
            "items": items,
            "regulation": regulation,
        }
        text = RENDERERS[name](bundle)
        facts_items = []
        for item in items:
            facts_items.append({
                "item_id": item["item_id"],
                "requirement": item["requirement"],
                "carrier_practice": item["carrier_practice"],
                "meets_standard": item["meets_standard"],
            })
        rows.append({
            "id": "v-s1485-" + str(i).zfill(2),
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": {
                "carrier": carrier,
                "document_type": doc_type,
                "regulation": regulation,
                "requirements": facts_items,
            },
        })
    return rows


def wording_key(text):
    parts = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            parts.append(" ")
        elif text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            parts.append("0")
        else:
            parts.append(text[i])
            i += 1
    return "".join(parts).strip()


def fold_input(text):
    return " ".join(text.lower().split())


def line_has_mark(line, item_id, mark):
    if not stated(line, item_id):
        return False
    if mark == "yes":
        if any(stated(line, cue) for cue in NO_CUES):
            return False
        return any(stated(line, cue) for cue in YES_CUES)
    if any(stated(line, cue) for cue in YES_CUES):
        return False
    return any(stated(line, cue) for cue in NO_CUES)


def audit(rows, n):
    if len(rows) != n:
        raise SystemExit("row count")
    ids = set()
    folded = set()
    wordings = {}
    types = set()
    marks = set()
    kinds = set()
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise SystemExit("row keys")
        ident = row["id"]
        if not ident.startswith("v-"):
            raise SystemExit("id prefix")
        rest = ident[2:]
        if not (1 <= len(rest) <= 40):
            raise SystemExit("id length")
        for ch in rest:
            if not (ch.isalnum() or ch == "-"):
                raise SystemExit("id char")
        if ident in ids:
            raise SystemExit("dup id")
        ids.add(ident)
        if row["sample_no"] != SAMPLE_NO or not isinstance(row["sample_no"], int):
            raise SystemExit("sample")
        text = row["input"]
        if not isinstance(text, str) or not text.strip():
            raise SystemExit("empty input")
        folded_key = fold_input(text)
        if folded_key in folded:
            raise SystemExit("dup input")
        folded.add(folded_key)
        wkey = wording_key(text)
        wordings[wkey] = wordings.get(wkey, 0) + 1
        for banned in ("meets_standard", "document_type", "carrier_practice", "expected"):
            if banned in text:
                raise SystemExit("schema echo")
        facts = row["facts"]
        if set(facts) != {"carrier", "document_type", "regulation", "requirements"}:
            raise SystemExit("fact keys")
        carrier = facts["carrier"]
        if not isinstance(carrier, str) or carrier.strip() != carrier or not carrier.strip():
            raise SystemExit("carrier")
        if carrier[-1] in ".,;:!":
            raise SystemExit("carrier punct")
        if not stated(text, carrier):
            raise SystemExit("carrier missing")
        doc_type = facts["document_type"]
        if doc_type not in DOC_CUES:
            raise SystemExit("doc type")
        types.add(doc_type)
        found_types = set()
        for dt, phrases in DOC_CUES.items():
            for phrase in phrases:
                if stated(text, phrase):
                    found_types.add(dt)
        if found_types != {doc_type}:
            raise SystemExit("cue types")
        regulation = facts["regulation"]
        if not isinstance(regulation, str) or not regulation.strip() or not stated(text, regulation):
            raise SystemExit("regulation")
        if "safety standards" in text:
            kinds.add("safety standard")
        if "regulations" in text:
            kinds.add("regulation")
        reqs = facts["requirements"]
        if not isinstance(reqs, list) or not reqs:
            raise SystemExit("requirements")
        local_marks = []
        seen_ids = set()
        lines = text.split(NL)
        for item in reqs:
            if set(item) != {"item_id", "requirement", "carrier_practice", "meets_standard"}:
                raise SystemExit("item keys")
            for field in ("item_id", "requirement", "carrier_practice"):
                value = item[field]
                if not isinstance(value, str) or value.strip() != value or not value.strip():
                    raise SystemExit("blank item")
                if not stated(text, value):
                    raise SystemExit("missing fact")
            if item["item_id"] in seen_ids:
                raise SystemExit("dup item")
            seen_ids.add(item["item_id"])
            mark = item["meets_standard"]
            if mark not in ("yes", "no"):
                raise SystemExit("mark")
            marks.add(mark)
            local_marks.append(mark)
            if not any(line_has_mark(line, item["item_id"], mark) for line in lines):
                raise SystemExit("mark line")
        if local_marks and all(mark == "yes" for mark in local_marks):
            for cue in NO_CUES:
                if stated(text, cue):
                    raise SystemExit("no cue in yes file")
        if local_marks and all(mark == "no" for mark in local_marks):
            for cue in YES_CUES:
                if stated(text, cue):
                    raise SystemExit("yes cue in no file")
    if n >= 3 and types != set(DOC_CUES):
        raise SystemExit("type coverage")
    if n >= 2 and marks != {"yes", "no"}:
        raise SystemExit("mark coverage")
    if n >= 2 and kinds != {"regulation", "safety standard"}:
        raise SystemExit("kind coverage")
    for count in wordings.values():
        if count * 2 > n:
            raise SystemExit("wording variety")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args()
    if args.per_task < 0:
        sys.stderr.write("per-task must be >= 0" + NL)
        sys.exit(2)
    rows = build_rows(args.seed, args.per_task)
    audit(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == "__main__":
    main()
