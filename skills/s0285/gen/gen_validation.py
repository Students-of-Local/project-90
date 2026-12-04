#!/usr/bin/env python3
# Blind validation cases for O*NET sample 285.
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 285

CUES = {
    "requirement": ["Requirement:", "Req:", "Must meet:"],
    "architecture": ["Design:", "Architecture:", "Component:"],
    "interface": ["Interface:", "API:", "Protocol:"],
    "prerequisite": ["Prereq:", "Prerequisite:", "Before you install:"],
    "install_step": ["Step:", "Install:", "Run:"],
    "verify_step": ["Verify:", "Check:", "Test after install:"],
    "contact": ["Owner:", "Contact:", "On-call:"],
    "known_issue": ["Known issue:", "Caveat:", "Warning:"],
    "environment": ["Host:", "Environment:", "Network:"],
}

GROUPS = {
    "requirement": 0,
    "architecture": 0,
    "interface": 0,
    "prerequisite": 1,
    "install_step": 1,
    "verify_step": 1,
    "contact": 2,
    "known_issue": 2,
    "environment": 2,
}

POOL = {
    "requirement": [
        ("pct", "Keep the dispatch error rate under 1%"),
        ("pct", "Hold label reprints under 5 percent of daily volume"),
        ("pct", "Serve badge reads at 99% within 1 second"),
        ("thou", "Allow a backlog of 2,500 open work items"),
        ("thou", "Store up to 10,000 label images on the local cache"),
        ("thou", "Accept a peak of 4,000 scans per hour"),
        ("plain", "Badge login is required on every dispatch screen"),
        ("plain", "Retain order history for 18 months online"),
        ("plain", "Refuse a session that stays idle longer than 30 minutes"),
    ],
    "architecture": [
        ("tier", "A 3-tier split across browser, application service, and database"),
        ("tier", "Edge proxy terminates TLS ahead of the application tier"),
        ("tier", "Batch jobs run beside the request path, not inside it"),
        ("plain", "Queue workers sit beside the application service"),
        ("plain", "A read replica serves reports while the primary takes writes"),
        ("plain", "The cache sits in front of the catalog database"),
    ],
    "interface": [
        ("proto", "REST over HTTPS with JSON bodies"),
        ("proto", "MQTT for the yard sensor radios"),
        ("proto", "gRPC between the gateway and the rating service"),
        ("plain", "CSV file drops land on the SFTP inbox"),
        ("plain", "A JSON webhook fires when a job completes"),
        ("plain", "AMQP 0.9.1 carries job messages on the internal broker"),
    ],
    "prerequisite": [
        ("ports", "Open firewall ports 443, 8443 from the office side"),
        ("ports", "Allow inbound ports 22, 443 from the jump host"),
        ("ports", "Permit sensor ports 1883, 8883 through the plant firewall"),
        ("plain", "Install Java 17 on the host before any setup script"),
        ("plain", "Create service account svc-dispatch with logon as a service"),
        ("plain", "Load the site certificate into the local trust store"),
    ],
    "install_step": [
        ("cmd", "setup.sh --prod from the release directory"),
        ("cmd", "migrate.py --apply 14 against the primary database"),
        ("cmd", "vendor-setup --quiet --target /opt/app"),
        ("plain", "Copy the env file into /etc/app/app.env"),
        ("plain", "Register the service unit and start it"),
        ("plain", "Import the seed catalog from the nightly dump"),
    ],
    "verify_step": [
        ("money", "Match the sample invoice to $1,250 before sign-off"),
        ("money", "Confirm the test cart shows $40.00 before tender"),
        ("money", "Agree the deposit line to $2,500.00 on the stub"),
        ("plain", "Request /health and confirm status OK"),
        ("plain", "Sign in as the test clerk and place a practice order"),
        ("plain", "Confirm the replica lags by no more than 2 seconds"),
    ],
    "contact": [
        ("person", "Dana Whitfield from the platform team"),
        ("person", "Luis Ortega, night desk"),
        ("person", "Priya Raman, vendor coordinator"),
        ("plain", "Helen Cho on the site reliability rota"),
        ("plain", "Marco Ellison for facilities questions"),
        ("plain", "Greta Holm as the application owner"),
    ],
    "known_issue": [
        ("neg", "Clock skew of -2 seconds drops the auth handshake"),
        ("neg", "A probe offset of -15 milliseconds marks the link degraded"),
        ("neg", "Treat a cabinet reading of -40 as a failed sensor"),
        ("plain", "Reports run slowly after midnight"),
        ("plain", "Search ignores hyphenated part numbers"),
        ("plain", "The bay tile stays stale until a manual refresh"),
    ],
    "environment": [
        ("cidr", "10.16.0.0/24 behind the plant firewall"),
        ("cidr", "10.8.12.0/24 on the warehouse VLAN"),
        ("cidr", "192.168.40.0/24 for the lab benches"),
        ("plain", "Linux host in rack B at the inland warehouse"),
        ("plain", "Staging uses the blue namespace and production uses green"),
        ("plain", "The service runs in the regional container cluster"),
    ],
}

RECIPES = [
    [
        ("requirement", "pct"),
        ("architecture", "tier"),
        ("interface", "proto"),
        ("prerequisite", "ports"),
        ("install_step", "cmd"),
        ("verify_step", "plain"),
        ("contact", "person"),
        ("environment", "cidr"),
    ],
    [
        ("prerequisite", "plain"),
        ("install_step", "cmd"),
        ("install_step", "plain"),
        ("verify_step", "money"),
        ("requirement", "thou"),
        ("architecture", "plain"),
        ("known_issue", "neg"),
        ("contact", "person"),
    ],
    [
        ("contact", "person"),
        ("contact", "plain"),
        ("environment", "cidr"),
        ("known_issue", "neg"),
        ("interface", "plain"),
        ("requirement", "plain"),
        ("install_step", "plain"),
        ("verify_step", "plain"),
    ],
    [
        ("prerequisite", "ports"),
        ("install_step", "cmd"),
        ("verify_step", "money"),
        ("architecture", "tier"),
        ("known_issue", "plain"),
    ],
    [
        ("requirement", "thou"),
        ("requirement", "pct"),
        ("architecture", "plain"),
        ("interface", "proto"),
        ("install_step", "plain"),
        ("environment", "plain"),
        ("contact", "person"),
    ],
    [
        ("architecture", "tier"),
        ("interface", "plain"),
        ("requirement", "plain"),
        ("prerequisite", "plain"),
        ("verify_step", "plain"),
        ("environment", "cidr"),
        ("known_issue", "neg"),
    ],
    [
        ("prerequisite", "ports"),
        ("prerequisite", "plain"),
        ("install_step", "cmd"),
        ("install_step", "plain"),
        ("verify_step", "money"),
        ("requirement", "pct"),
        ("contact", "plain"),
        ("known_issue", "plain"),
    ],
    [
        ("known_issue", "neg"),
        ("known_issue", "plain"),
        ("environment", "cidr"),
        ("environment", "plain"),
        ("contact", "person"),
        ("architecture", "plain"),
        ("install_step", "cmd"),
        ("verify_step", "plain"),
    ],
    [
        ("install_step", "cmd"),
        ("install_step", "plain"),
        ("verify_step", "money"),
        ("prerequisite", "ports"),
        ("interface", "proto"),
        ("contact", "person"),
        ("requirement", "thou"),
    ],
    [
        ("contact", "person"),
        ("environment", "plain"),
        ("known_issue", "neg"),
        ("requirement", "pct"),
        ("architecture", "tier"),
        ("interface", "plain"),
        ("prerequisite", "plain"),
        ("verify_step", "plain"),
    ],
]

SYSTEMS = [
    "Northwind Freight Dispatch Console",
    "Cedar Ridge Lab Sample Tracker",
    "Marlowe Transit Fare Gateway",
    "Pinion Municipal Permit Desk",
    "Ashford Grain Elevator Monitor",
    "Quill Binder Archive Index",
    "Red Kettle Catering Roster",
    "Sable Point Buoy Telemetry",
    "Ironwood County Tax Ledger",
    "Brightlane Pharmacy Queue",
    "Holt Conveyor Yard Planner",
    "Mesa Verde Water Meter Hub",
    "Larkspur Library Hold Shelf",
    "Copperline Mine Vent Monitor",
    "Westbay Ferry Berth Board",
]

AUTHORS = [
    "Adele Frost",
    "Jonah Blake",
    "Mina Patel",
    "Chris Calder",
    "Ruth Ellison",
    "Owen Briggs",
    "Sara Nguyen",
    "Paul Herrera",
    "Ivy Lang",
    "Theo Marsh",
]

DESKS = [
    "platform desk",
    "change bridge",
    "night operations",
    "site reliability desk",
    "warehouse systems desk",
]

PLACES = [
    "Red Hollow",
    "Mill Creek",
    "East Lantern",
    "Dry Bend",
    "Crow Field",
    "Port Sable",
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

TOKENS = [
    "amber",
    "basil",
    "cinder",
    "dovetail",
    "elm",
    "flint",
    "gorse",
    "hearth",
    "iris",
    "juniper",
    "kelp",
    "lark",
    "moss",
    "nimbus",
    "oak",
    "pebble",
    "quartz",
    "reed",
    "thyme",
    "thorn",
]

DECOYS = [
    "Runbook: stored in the cabinet and not a field label",
    "Checkpoint: informal note and not a verify line",
    "Requirements: draft targets from an older quarter",
    "Steps: draft sequence erased after the review",
    "Warnings: spoken on the bridge and not written as labels",
    "Hosts: listed on the rack map rather than this sheet",
    "Designs: older sketches stay in the archive cabinet",
    "Contacts: see the org chart for people who are absent today",
    "Networks: guest wifi is outside this work",
    "Checks: informal glances are not the verify record",
    "Required: 2 people on the change bridge",
    "Spec: unofficial sketch left on the whiteboard",
    "Note: badge access expires at shift change",
    "Todo: return the borrowed console cable",
    "Reminder: park the cart away from the rack",
    "Installs: a previous attempt was rolled back last winter",
    "Must meet the crew at the dock ahead of the window",
    "Before you install the banner, read every labelled line",
]

CHATTER = [
    "The paper copy stays with the cabinet drawing.",
    "Shift lead asked for plain language around the field labels.",
    "Commercial terms stay in the master agreement.",
    "Readers copy field labels into the build folder and leave the prose.",
    "Time on this sheet is local plant time.",
    "Filed after the walkthrough on the mezzanine.",
    "Night crew returns the signed sheet to the window clerk.",
    "Plant security keeps the visitor log apart from this packet.",
    "The whiteboard sketch was erased after the review.",
    "Freight elevator time is booked on a different form.",
]

SPELLED = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "hundred",
    "thousand",
)


class Draw:
    def __init__(self, seed, n):
        self.k = 0
        self.root = hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def _num(self):
        mixed = hashlib.sha256(self.root + str(self.k).encode()).digest()
        self.k += 1
        return int.from_bytes(mixed[:8], "big")

    def randint(self, lo, hi):
        return lo + self._num() % (hi - lo + 1)

    def pick(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def shuffle(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
        return items


def seed_shuffle(seed, seq, label):
    items = list(seq)
    for i in range(len(items) - 1, 0, -1):
        digest = hashlib.sha256(f"{seed}-{label}-{i}".encode()).digest()
        j = int.from_bytes(digest[:4], "big") % (i + 1)
        items[i], items[j] = items[j], items[i]
    return items


def token_for(index):
    if index < len(TOKENS):
        return TOKENS[index]
    extra = TOKENS[index % len(TOKENS)]
    stem = TOKENS[(index // len(TOKENS)) % len(TOKENS)]
    return stem + "-" + extra


def email_for(author):
    first, last = author.lower().split()
    return first + "." + last + "@plant.invalid"


def name_line(style, system_name):
    if style == 0:
        return "System: " + system_name
    if style == 1:
        return "Notes heading: " + system_name
    return "Build: " + system_name


def choose_text(draw, kind, tag, used):
    options = [text for item_tag, text in POOL[kind] if item_tag == tag and text not in used]
    if not options:
        options = [text for item_tag, text in POOL[kind] if text not in used]
    if not options:
        raise SystemExit("pool exhausted for " + kind)
    text = draw.pick(options)
    used.add(text)
    return text


def choose_cue(draw, kind, text, used_cues, index):
    start = draw.randint(0, 2)
    ordered = []
    for step in range(3):
        cue = CUES[kind][(start + index + step) % 3]
        if cue in used_cues:
            continue
        bare = cue[:-1]
        if text.startswith(bare):
            continue
        ordered.append(cue)
    if not ordered:
        ordered = [cue for cue in CUES[kind] if cue not in used_cues] or list(CUES[kind])
    cue = ordered[0]
    used_cues.add(cue)
    return cue


def arrange(draw, notes):
    mode = draw.randint(0, 4)
    if mode == 4:
        return draw.shuffle(notes)
    buckets = [[], [], []]
    for note in notes:
        buckets[GROUPS[note["kind"]]].append(note)
    orders = ((0, 1, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0))
    out = []
    for group in orders[mode]:
        out.extend(buckets[group])
    return out


def build_notes(draw, index):
    used = set()
    used_cues = {kind: set() for kind in CUES}
    notes = []
    for kind, tag in RECIPES[index % len(RECIPES)]:
        text = choose_text(draw, kind, tag, used)
        cue = choose_cue(draw, kind, text, used_cues[kind], index)
        notes.append({"text": text, "kind": kind, "cue": cue})
    return arrange(draw, notes)


def build_body(draw, notes, decoys):
    lines = [decoys[0], ""]
    last_gap = len(notes) - 2
    for idx, note in enumerate(notes):
        if idx == 1 and len(decoys) > 1:
            lines.append(decoys[1])
        if draw.randint(0, 2) == 0:
            lines.append(draw.pick(CHATTER))
        lines.append(note["cue"] + " " + note["text"])
        if idx == last_gap and len(decoys) > 2:
            lines.append(decoys[2])
    lines.append("")
    return lines


def rotate(draw, lines):
    if len(lines) < 2:
        return list(lines)
    k = draw.randint(0, len(lines) - 1)
    return list(lines[k:]) + list(lines[:k])


def packet(draw, index, system_name, token, notes):
    author = draw.pick(AUTHORS)
    desk = draw.pick(DESKS)
    place = draw.pick(PLACES)
    month_i = draw.randint(0, 11)
    day = draw.randint(2, 27)
    date_long = str(day) + " " + MONTHS[month_i] + " 2026"
    date_iso = "2026-" + f"{month_i + 1:02d}" + "-" + f"{day:02d}"
    heading = name_line(index % 3, system_name)
    fixed = DECOYS[index % len(DECOYS)]
    rest = [item for item in DECOYS if item != fixed]
    decoys = [fixed] + draw.shuffle(rest)[:2]
    body = build_body(draw, notes, decoys)
    ctx = {
        "author": author,
        "email": email_for(author),
        "desk": desk,
        "place": place,
        "date_long": date_long,
        "date_iso": date_iso,
        "heading": heading,
        "system_name": system_name,
        "token": token,
        "body": body,
    }
    return render(index % 10, draw, ctx)


def render(layout, draw, ctx):
    heading = ctx["heading"]
    body = ctx["body"]
    system_name = ctx["system_name"]
    author = ctx["author"]
    token = ctx["token"]
    place = ctx["place"]
    desk = ctx["desk"]
    date_long = ctx["date_long"]
    if layout == 0:
        header = rotate(draw, [
            "To: " + desk,
            "From: " + author,
            "Date: " + date_long,
            "Subject: drawing-set packet for the spring window",
        ])
        lines = [
            "MEMORANDUM",
            *header,
            "",
            heading,
            "",
            "The packet is filed under " + system_name + ".",
            "Staff wrote this memorandum to document the design specifications for the drawing set. They document the installation instructions in the same packet, and they document the other system-related information beside those lines.",
            "Prose in this memorandum is discussion. Field labels carry the record.",
            "",
            *body,
            "Distribution: site desk, change bridge, and the vendor folder.",
            "Clerk token: " + token,
        ]
    elif layout == 1:
        header = rotate(draw, [
            "Order code: WK-" + token,
            "Opened by: " + author,
            "Site: " + place,
            "Desk: " + desk,
        ])
        lines = [
            "WORK ORDER",
            *header,
            "",
            heading,
            "",
            "Perform the work on " + system_name + " during the late shift.",
            "The night crew uses this work order to document the installation instructions they will follow. The order also documents the design specifications and documents the other system-related information so nobody relies on memory.",
            "",
            "Crew instructions",
            *body,
            "Return the signed order to the window clerk before the next shift.",
            "Binder token: " + token,
        ]
    elif layout == 2:
        header = rotate(draw, [
            "From: " + ctx["email"],
            "To: system-records@plant.invalid",
            "Sent: " + date_long,
            "Subject: packet for the records cabinet",
        ])
        lines = [
            "EMAIL TRANSCRIPT",
            *header,
            "",
            heading,
            "",
            "Records should attach this message to " + system_name + ".",
            "Use this message to document the other system-related information the records desk asked to keep. The message also documents the design specifications and the installation instructions so the folder stays complete.",
            "",
            "Hello records desk,",
            *body,
            "Thank you,",
            author,
            "Message token: " + token,
        ]
    elif layout == 3:
        header = rotate(draw, [
            "Window: " + date_long + ", late shift",
            "Place: " + place,
            "Author: " + author,
        ])
        lines = [
            "INSTALLATION RECORD",
            *header,
            "",
            heading,
            "",
            "Installers bring this record when they touch " + system_name + ".",
            "Use this record to document the installation instructions for the window. It also documents the design specifications and documents the other system-related information the installer needs on site.",
            "",
            "How to use this record",
            *body,
            "Close the window only after the verify lines have been walked.",
            "Sheet token: " + token,
        ]
    elif layout == 4:
        header = rotate(draw, [
            "Printed: " + ctx["date_iso"],
            "Keeper: " + author,
            "Page marker: " + token,
            "Site: " + place,
        ])
        lines = [
            "DESIGN REGISTER EXTRACT",
            *header,
            "",
            heading,
            "",
            "Rows below belong to " + system_name + ".",
            "The keeper uses this extract to document the design specifications as labelled rows. The extract documents the installation instructions and documents the other system-related information so the register matches the full set.",
            "",
            "Column note",
            *body,
            "End of extract. Hand corrections belong on a new row, not in the margin.",
            "Register token: " + token,
        ]
    elif layout == 5:
        header = rotate(draw, [
            "Author: " + author,
            "Status: accepted for the " + place + " site",
            "Date: " + date_long,
            "Desk: " + desk,
        ])
        lines = [
            "DESIGN DECISION WRITEUP",
            *header,
            "",
            heading,
            "",
            "The accepted design belongs to " + system_name + ".",
            "Use this writeup to document the design specifications in labelled lines rather than slides. It also documents the installation instructions and the other system-related information in the same place.",
            "",
            "Decision",
            *body,
            "Revisit this writeup if the host line or the protocol line changes.",
            "Writeup token: " + token,
        ]
    elif layout == 6:
        header = rotate(draw, [
            "Vendor crew: Holloway Field Services",
            "Customer place: " + place,
            "Prepared by: " + author,
            "Prepared on: " + date_long,
        ])
        lines = [
            "FIELD SERVICES EXCERPT",
            *header,
            "",
            heading,
            "",
            "Holloway will install " + system_name + " under this excerpt.",
            "The field crew carries this excerpt to document the installation instructions. The excerpt documents the design specifications and documents the other system-related information copied from the customer packet.",
            "",
            "Excerpt purpose",
            *body,
            "Holloway returns this excerpt with the punch list. Commercial rates sit outside this excerpt.",
            "Excerpt token: " + token,
        ]
    elif layout == 7:
        header = rotate(draw, [
            "Bulletin mark: " + token,
            "Posted: " + date_long,
            "Audience: " + desk,
            "Place: " + place,
        ])
        lines = [
            "OPERATIONS BULLETIN",
            *header,
            "",
            heading,
            "",
            "Shop staff keep this bulletin with " + system_name + ".",
            "Operations posted this bulletin to document the other system-related information on the shop board. The bulletin documents the design specifications and documents the installation instructions so another packet is unnecessary.",
            "",
            "Why this bulletin exists",
            *body,
            "Take this bulletin down when the next revision is posted on the shop board.",
            "Bulletin token: " + token,
        ]
    elif layout == 8:
        header = rotate(draw, [
            "Change lead: " + author,
            "Site: " + place,
            "When: " + date_long,
            "Desk: " + desk,
        ])
        lines = [
            "CUTOVER SHEET",
            *header,
            "",
            heading,
            "",
            "The cutover lead owns the window for " + system_name + ".",
            "The change lead uses this sheet to document the installation instructions for the cutover. The sheet documents the design specifications so a step cannot fight the design, and it documents the other system-related information so calls reach the named owner.",
            "",
            "Sheet purpose",
            *body,
            "After the window, file this sheet in the change drawer.",
            "Cutover token: " + token,
        ]
    else:
        header = rotate(draw, [
            "Group: system review",
            "Scribe: " + author,
            "When: " + date_long,
            "Where: " + place + " conference room",
        ])
        lines = [
            "MEETING MINUTES",
            *header,
            "",
            heading,
            "",
            "The review group walked through " + system_name + ".",
            "These minutes document the other system-related information the room agreed to keep. They document the design specifications and document the installation instructions so the decision lives in a single file.",
            "",
            "What the room agreed",
            *body,
            "Adjourned with the action to file these minutes in the system folder.",
            "Minutes token: " + token,
        ]
    return "\n".join(lines)


def row_id(seed, index):
    digest = hashlib.sha256(f"{seed}-{SAMPLE_NO}-{index}".encode()).hexdigest()[:8]
    return "v-" + str(SAMPLE_NO) + "-" + f"{index:02d}" + "-" + digest


def build_row(seed, index, system_name, token):
    draw = Draw(seed, index)
    notes = build_notes(draw, index)
    text = packet(draw, index, system_name, token, notes)
    facts = {
        "system_name": system_name,
        "notes": [{"text": note["text"], "kind": note["kind"]} for note in notes],
    }
    return {
        "id": row_id(seed, index),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def cue_pairs():
    pairs = []
    for kind, cues in CUES.items():
        for cue in cues:
            pairs.append((cue, kind))
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    return pairs


def extract_notes(text):
    found = []
    pairs = cue_pairs()
    for line in text.split("\n"):
        for cue, kind in pairs:
            if line.startswith(cue):
                found.append({"text": line[len(cue):].strip(), "kind": kind})
                break
    return found


def whole_phrase(haystack, phrase):
    if not phrase or phrase.strip() == "":
        return False
    start = 0
    while True:
        i = haystack.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or not haystack[i - 1].isalnum()
        end = i + len(phrase)
        after_ok = end == len(haystack) or not haystack[end].isalnum()
        if before_ok and after_ok:
            return True
        start = i + 1


def collapse_digits(text):
    out = []
    prev_digit = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                out.append("0")
            prev_digit = True
        else:
            out.append(ch)
            prev_digit = False
    return "".join(out)


def wording_key(text):
    return " ".join(collapse_digits(text).lower().split())


def fold_key(text):
    return " ".join(text.lower().split())


def assert_number_style(text, where):
    padded = " " + text.lower() + " "
    for word in SPELLED:
        if (" " + word + " ") in padded:
            raise SystemExit("spelled number in " + where)
    i = 0
    while i < len(text) - 1:
        if text[i] == "-" and text[i + 1] == " ":
            j = i + 1
            while j < len(text) and text[j] == " ":
                j += 1
            if j < len(text) and text[j].isdigit():
                raise SystemExit("split negative in " + where)
        i += 1


def assert_pools():
    texts = []
    for kind, items in POOL.items():
        if kind not in CUES:
            raise SystemExit("unknown kind")
        for tag, text in items:
            if text != text.strip() or text.strip() == "":
                raise SystemExit("bad pool text")
            if "\n" in text or "  " in text:
                raise SystemExit("messy pool text")
            assert_number_style(text, kind)
            texts.append(text)
    for i, left in enumerate(texts):
        for right in texts[i + 1:]:
            if left in right or right in left:
                raise SystemExit("pool overlap")
    pairs = cue_pairs()
    for decoy in DECOYS:
        for cue, kind in pairs:
            if decoy.startswith(cue):
                raise SystemExit("decoy uses a cue")
        assert_number_style(decoy, "decoy")
    for line in CHATTER:
        for cue, kind in pairs:
            if line.startswith(cue):
                raise SystemExit("chatter uses a cue")


def valid_id(value):
    if not value.startswith("v-"):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    return all(ch.isalnum() or ch == "-" for ch in rest)


def validate(rows, per_task):
    if len(rows) != per_task:
        raise SystemExit("row count")
    ids = set()
    folds = set()
    wordings = {}
    kinds = set()
    phrases = (
        "design specifications",
        "installation instructions",
        "other system-related information",
    )
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise SystemExit("row keys")
        if not valid_id(row["id"]) or row["id"] in ids:
            raise SystemExit("bad id")
        ids.add(row["id"])
        if row["sample_no"] != SAMPLE_NO or not isinstance(row["sample_no"], int):
            raise SystemExit("sample_no")
        facts = row["facts"]
        if set(facts) != {"system_name", "notes"}:
            raise SystemExit("facts keys")
        system_name = facts["system_name"]
        if not isinstance(system_name, str) or system_name.strip() == "":
            raise SystemExit("system name")
        if not isinstance(facts["notes"], list) or len(facts["notes"]) < 1:
            raise SystemExit("notes")
        text = row["input"]
        if not isinstance(text, str):
            raise SystemExit("input type")
        folded = fold_key(text)
        if folded in folds:
            raise SystemExit("duplicate input")
        folds.add(folded)
        key = wording_key(text)
        wordings[key] = wordings.get(key, 0) + 1
        if not whole_phrase(text, system_name):
            raise SystemExit("system name missing")
        extracted = extract_notes(text)
        if len(extracted) != len(facts["notes"]):
            raise SystemExit("note count")
        groups_hit = set()
        for got, want in zip(extracted, facts["notes"]):
            if set(want) != {"text", "kind"}:
                raise SystemExit("note keys")
            if got["text"] != want["text"] or got["kind"] != want["kind"]:
                raise SystemExit("note mismatch")
            if want["kind"] not in CUES or want["text"].strip() == "":
                raise SystemExit("bad note")
            if not whole_phrase(text, want["text"]):
                raise SystemExit("text missing")
            assert_number_style(want["text"], "note")
            kinds.add(want["kind"])
            groups_hit.add(GROUPS[want["kind"]])
        if groups_hit != {0, 1, 2}:
            raise SystemExit("coverage groups")
        for phrase in phrases:
            if phrase not in text:
                raise SystemExit("missing phrase")
    if per_task and len(kinds) < 2:
        raise SystemExit("enum variety")
    if per_task:
        most = max(wordings.values())
        if most * 2 > per_task:
            raise SystemExit("wording variety")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Blind validation cases for sample 285")
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True, dest="per_task")
    args = parser.parse_args(argv)
    if args.per_task < 0:
        raise SystemExit(2)
    assert_pools()
    systems = seed_shuffle(args.seed, SYSTEMS, "systems")
    rows = []
    for index in range(args.per_task):
        system_name = systems[index % len(systems)]
        if index >= len(systems):
            system_name = system_name + " " + token_for(index).title()
        rows.append(build_row(args.seed, index, system_name, token_for(index)))
    validate(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
