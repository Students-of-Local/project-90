#!/usr/bin/env python3
"""Blind cases for reviewing a physician MRI order against the booked exam."""

import argparse
import datetime
import hashlib
import json
import sys


def sha(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


REGION_CUES = {
    "brain": ["MRI brain", "MRI head"],
    "cervical_spine": ["cervical spine", "C-spine"],
    "lumbar_spine": ["lumbar spine", "L-spine"],
    "knee": ["knee"],
    "shoulder": ["shoulder"],
    "abdomen": ["abdomen"],
}
# "without and with contrast" and "w/o and w/ contrast" also contain a
# with-contrast cue, so the generator uses "pre and post contrast" only.
CONTRAST_CUES = {
    "no_contrast": ["without contrast", "w/o contrast", "non-contrast"],
    "with_contrast": ["with contrast", "with IV contrast", "w/ contrast"],
    "both": ["pre and post contrast"],
}
LAT_CUES = {
    "left": ["left", "LT"],
    "right": ["right", "RT"],
    "bilateral": ["bilateral", "both sides"],
    "not_stated": ["side not stated", "laterality blank"],
    "not_applicable": ["N/A", "midline"],
}
SIG_CUES = {
    "yes": ["Electronically signed by", "e-signed"],
    "no": ["NOT SIGNED", "signature missing", "unsigned"],
}
# "reason for exam left blank" contains the laterality cue "left".
IND_CUES = {
    "yes": ["Clinical indication: given", "reason for exam stated"],
    "no": ["Clinical indication: not provided"],
}
TABLES = (REGION_CUES, CONTRAST_CUES, LAT_CUES, SIG_CUES, IND_CUES)

DOCTORS = [
    "Elena Cho",
    "Marcus Hale",
    "Priya Shah",
    "Owen Blake",
    "Nadia Petrov",
    "Helen Ortiz",
    "Simon Adler",
    "Grace Kim",
    "Victor Lang",
    "Ruth Okonkwo",
]
PATIENTS = [
    "Jordan Hale",
    "Avery Quinn",
    "Samir Cole",
    "Riley Brooks",
    "Casey Nguyen",
    "Morgan Ellis",
    "Devon Park",
    "Skyler Ramos",
    "Jamie Cho",
    "Rowan Patel",
]
SITES = [
    "Cedar Valley Imaging",
    "Northwind Medical Center",
    "Harbor View Hospital",
    "Maple Street Clinic",
    "Westfield Outpatient Pavilion",
    "Lakeside Community Hospital",
    "Ironwood Health Campus",
    "Summit Ridge Medical",
    "Clearwater Regional",
    "Oakmont Specialty Center",
]
NOTES = [
    "Packet received at the control desk and clipped to the day folder.",
    "Patient is awake, gowned, and waiting in the holding area.",
    "Magnet time is held on the afternoon board.",
    "Coil request was sent to the equipment room.",
    "Front desk confirmed the insurance authorization is on file.",
    "Interpreter is not required for this visit.",
    "The printed packet was checked against the wristband.",
    "Transport will bring the patient from the ward.",
    "Prior images were requested from the archive.",
    "The charge tech placed this packet in the review stack.",
]
PRIORITIES = ["routine", "stat", "urgent", "add-on", "timed"]
MARKS = [
    "alpha", "bravo", "cedar", "delta", "echo", "foxtrot", "ginger", "harbor",
    "ivory", "juniper", "kelp", "lotus", "maple", "north", "olive", "poplar",
    "quartz", "river", "spruce", "willow", "amber", "birch", "cloud", "drift",
    "ember", "flint", "grove", "hazel", "indigo", "jasper",
]
POOLS = {
    "low": [13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 26, 27, 28, 29],
    "mid": [31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 51, 52, 53, 54, 55, 56, 57, 58, 59],
    "high": [60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 101, 102, 103, 104, 105, 106, 107, 108, 109, 111, 112, 113, 114, 115],
}

# Index picks the decision, not the wording. Every seed therefore reviews a
# signed match, a region conflict, a contrast conflict, a side conflict, an
# unsigned order, a missing indication, an unstated side, a low renal panel,
# and a booking dated before the order.
SCENARIOS = [
    ("yes", "yes", "knee", "no_contrast", "right", "knee", "no_contrast", "right", "high", "after"),
    ("yes", "yes", "brain", "no_contrast", "not_applicable", "lumbar_spine", "no_contrast", "not_applicable", "high", "after"),
    ("yes", "yes", "abdomen", "both", "not_applicable", "abdomen", "with_contrast", "not_applicable", "low", "after"),
    ("yes", "yes", "shoulder", "with_contrast", "left", "shoulder", "with_contrast", "right", "mid", "after"),
    ("no", "yes", "cervical_spine", "no_contrast", "not_applicable", "cervical_spine", "no_contrast", "not_applicable", "mid", "after"),
    ("yes", "no", "lumbar_spine", "both", "not_applicable", "lumbar_spine", "both", "not_applicable", "high", "same"),
    ("yes", "yes", "knee", "no_contrast", "not_stated", "knee", "no_contrast", "left", "mid", "after"),
    ("no", "no", "abdomen", "with_contrast", "not_applicable", "shoulder", "no_contrast", "left", "low", "before"),
    ("yes", "yes", "shoulder", "both", "bilateral", "shoulder", "both", "bilateral", "high", "after"),
    ("yes", "yes", "brain", "with_contrast", "not_applicable", "brain", "no_contrast", "not_stated", "low", "after"),
]

REQUIRED = [
    "order_number",
    "order_date",
    "exam_date",
    "signature",
    "indication",
    "ordered_region",
    "ordered_contrast",
    "ordered_laterality",
    "scheduled_region",
    "scheduled_contrast",
    "scheduled_laterality",
    "egfr",
]


def die(msg):
    raise SystemExit(msg)


def pick(seq, digest, idx):
    return seq[digest[idx] % len(seq)]


def count_phrase(text, phrase):
    found = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return found
        before = text[i - 1] if i else ""
        end = i + len(phrase)
        after = text[end] if end < len(text) else ""
        if (before == "" or not before.isalnum()) and (after == "" or not after.isalnum()):
            found += 1
            start = end
        else:
            start = i + 1


def digit_runs(text):
    runs = []
    cur = []
    for ch in text:
        if ch.isdigit():
            cur.append(ch)
        elif cur:
            runs.append("".join(cur))
            cur = []
    if cur:
        runs.append("".join(cur))
    return runs


def shuffle_lines(pairs, digest, start):
    seq = list(range(len(pairs)))
    for k in range(len(seq) - 1, 0, -1):
        j = digest[(start + k) % 32] % (k + 1)
        seq[k], seq[j] = seq[j], seq[k]
    return [pairs[i][0] + pairs[i][1] for i in seq]


def render_sig(cue, doctor):
    if cue == "Electronically signed by":
        return f"Electronically signed by {doctor}, MD"
    if cue == "e-signed":
        return "Authentication: e-signed"
    if cue == "NOT SIGNED":
        return "Physician authentication: NOT SIGNED"
    if cue == "signature missing":
        return "Clerk flag: signature missing"
    if cue == "unsigned":
        return "Chart flag: unsigned"
    die("sig cue")


def make_dates(seed, i, mode):
    d = sha(seed, 10000 + i)
    start = datetime.date(2024 + (d[0] % 2), 1 + (d[1] % 12), 1 + (d[2] % 27))
    gap = 1 + (d[3] % 40)
    if mode == "same":
        opened = booked = start
    elif mode == "before":
        booked = start
        opened = start + datetime.timedelta(days=gap)
    else:
        opened = start
        booked = start + datetime.timedelta(days=gap)
    return opened.isoformat(), booked.isoformat()


def pick_egfr(seed, i, band, blob):
    pool = POOLS[band]
    d = sha(seed, 20000 + i)
    start = int.from_bytes(d[:2], "big")
    for t in range(len(pool)):
        value = pool[(start + t) % len(pool)]
        if str(value) not in blob:
            return value
    for value in range(120, 220):
        if str(value) not in blob:
            return value
    die("egfr")


def pick_order_number(seed, i, banned, used):
    for k in range(120):
        d = sha(seed, 30000 + i * 100 + k)
        num = 10000 + int.from_bytes(d[:4], "big") % 90000
        order_no = f"ORD-{num:05d}"
        if order_no in used:
            continue
        if any(b and b in order_no for b in banned):
            continue
        return order_no
    n = 10000 + (i * 97) % 90000
    for _ in range(90000):
        order_no = f"ORD-{n:05d}"
        if order_no not in used and not any(b and b in order_no for b in banned):
            return order_no
        n = 10000 if n >= 99999 else n + 1
    die("order number")


def cue_for(table, value, digest, idx, same_as):
    if same_as is not None:
        return same_as
    return pick(table[value], digest, idx)


def specs():
    def pack(purpose, ops, equip, metal, order_title, num_line, date_line, doc_line, o_labels, sched_title, exam_line, s_labels, lab, footer, sections, inline=False, codebook=None):
        header = [
            purpose,
            "{site}",
            ops,
            "Patient {patient}",
            "Ordering clinic: {clinic}",
            "{note}",
            "Priority {priority}",
            "Packet mark {mark}",
            equip,
            metal,
        ]
        if codebook:
            header.append(codebook)
        return {
            "header": header,
            "order_title": order_title,
            "order_meta": [num_line, date_line, doc_line],
            "o_labels": o_labels,
            "sched_title": sched_title,
            "sched_meta": [exam_line],
            "s_labels": s_labels,
            "lab": lab,
            "footer": [footer],
            "sections": sections,
            "inline": inline,
        }

    return [
        pack(
            "Outpatient requisition for pre-scan review of the physician order and the prescribed exam.",
            "The control desk assembled this packet so the technologist can read the physician order beside the booked appointment before the patient is brought into the scanning room.",
            "Coil set aside: array coil.",
            "Metal screen completed and filed.",
            "Referring physician order",
            "Requisition {order_number}",
            "Written {order_date}",
            "Ordering doctor {doctor}, MD",
            ("Procedure named on the order: ", "Contrast named on the order: ", "Side named on the order: "),
            "Booked visit attached from the schedule",
            "Appointment {exam_date}",
            ("Procedure named on the schedule: ", "Contrast named on the schedule: ", "Side named on the schedule: "),
            "Chemistry report line copied from the chart: eGFR {egfr}",
            "End of requisition packet.",
            ("header", "order", "sched", "lab", "footer"),
        ),
        pack(
            "Dayboard extract for review of the prescribed exam and the physician order.",
            "Printed from the dayboard for the technologist who checks the physician order against the slot before coil setup.",
            "Table setup notes array coil.",
            "Metal questionnaire is on file.",
            "Source document: physician order",
            "Order id {order_number}",
            "Date of the order {order_date}",
            "Physician {doctor}, MD",
            ("Ordered procedure: ", "Ordered contrast: ", "Ordered side: "),
            "Slot on the magnet schedule",
            "Date of exam {exam_date}",
            ("Booked procedure: ", "Booked contrast: ", "Booked side: "),
            "Renal panel copied onto the packet: eGFR {egfr}",
            "End of dayboard extract.",
            ("header", "sched", "lab", "order", "footer"),
        ),
        pack(
            "Scheduling note for review of the physician order and the prescribed exam.",
            "Scheduling sent this note with the physician order and the appointment copy attached as text.",
            "Equipment note: array coil.",
            "Screen for metal is complete.",
            "Physician order on file",
            "Filed as {order_number}",
            "Authored on {order_date}",
            "Author {doctor}, MD",
            ("Region on the filed order: ", "Contrast on the filed order: ", "Side on the filed order: "),
            "Appointment that was booked",
            "Visit date {exam_date}",
            ("Region on the appointment: ", "Contrast on the appointment: ", "Side on the appointment: "),
            "Serum value entered by the clerk: eGFR {egfr}",
            "End of scheduling note.",
            ("header", "lab", "order", "sched", "footer"),
        ),
        pack(
            "Fax packet held for review of the physician order and the prescribed exam.",
            "Transcription of an inbound physician order fax plus the schedule slip that was stapled behind it.",
            "Coil listed on the slip: array coil.",
            "Metal screen is complete.",
            "Transcribed physician order",
            "Fax id {order_number}",
            "Order opened {order_date}",
            "From {doctor}, MD",
            ("Fax region: ", "Fax contrast: ", "Fax side: "),
            "Schedule slip",
            "Slip date {exam_date}",
            ("Slip region: ", "Slip contrast: ", "Slip side: "),
            "Lab draw recorded for dosing review: eGFR {egfr}",
            "End of fax transcription.",
            ("header", "order", "lab", "sched", "footer"),
        ),
        pack(
            "Checklist for review of the physician order and the prescribed exam.",
            "Checklist the technologist marks while reading the physician order and the booked appointment.",
            "Room setup: array coil.",
            "Metal screen filed with the packet.",
            "Order block from the physician",
            "Number {order_number}",
            "Placed on {order_date}",
            "By {doctor}, MD",
            ("Area: ", "Contrast: ", "Lat: "),
            "Schedule block for the visit",
            "Slot date {exam_date}",
            ("Area booked: ", "Contrast booked: ", "Lat booked: "),
            "Panel result filed with the packet: eGFR {egfr}",
            "End of checklist.",
            ("header", "sched", "order", "lab", "footer"),
        ),
        pack(
            "Stamp card for review of the physician order and the prescribed exam.",
            "Card used at the console when the physician order stamp and the schedule stamp are read together.",
            "Console note: array coil.",
            "Metal questionnaire completed.",
            "First stamp, physician order",
            "Stamp id {order_number}",
            "Stamp date {order_date}",
            "Name on the stamp {doctor}, MD",
            (),
            "Second stamp, schedule",
            "Board date {exam_date}",
            (),
            "Recent draw listed for the technologist: eGFR {egfr}",
            "End of stamp card.",
            ("header", "order", "sched", "lab", "footer"),
            inline=True,
        ),
        pack(
            "Chart print for review of the physician order and the prescribed exam.",
            "Chart print for an inpatient coming to the department, with the physician order tab and the schedule tab copied onto one page.",
            "Transport note: array coil in the room.",
            "Metal screen completed on the ward.",
            "Orders tab from the physician",
            "Entry {order_number}",
            "Entered {order_date}",
            "Attending {doctor}, MD",
            ("Order text region: ", "Order text contrast: ", "Order text side: "),
            "Schedule tab for the visit",
            "Posted for {exam_date}",
            ("Schedule text region: ", "Schedule text contrast: ", "Schedule text side: "),
            "Outside lab transcription: eGFR {egfr}",
            "End of chart print.",
            ("header", "lab", "sched", "order", "footer"),
        ),
        pack(
            "Protocol cover for review of the physician order and the prescribed exam.",
            "Cover sheet placed on the magnet packet. It carries the physician order, the booked exam, and the renal lab.",
            "Protocol note: array coil.",
            "Metal screen sits in the jacket.",
            "What the physician prescribed",
            "Order {order_number}",
            "Created on {order_date}",
            "Prescriber {doctor}, MD",
            ("Prescribed region: ", "Prescribed contrast: ", "Prescribed side: "),
            "What was booked",
            "Magnet date {exam_date}",
            ("Booked region: ", "Booked contrast: ", "Booked side: "),
            "Value recorded before the slot: eGFR {egfr}",
            "End of protocol cover.",
            ("header", "sched", "lab", "order", "footer"),
        ),
        pack(
            "Register extract for review of the physician order and the prescribed exam.",
            "Register extract pulled for the scanning desk. The codebook sits above the physician order row and the schedule row.",
            "Device note: array coil.",
            "Metal screen flag is complete.",
            "Row copied from the physician order",
            "id {order_number}",
            "written {order_date}",
            "doctor {doctor}, MD",
            ("region=", "contrast=", "side="),
            "Row copied from the schedule",
            "DOS {exam_date}",
            ("region=", "contrast=", "side="),
            "Result field from the interface: eGFR {egfr}",
            "End of register extract.",
            ("header", "order", "sched", "lab", "footer"),
            codebook="Codebook: id is the requisition, the written date is when the physician wrote the order, DOS is the exam date, and the lab row is the renal panel. Region, contrast, and side are copied from the source row.",
        ),
        pack(
            "Huddle sheet for review of the physician order and the prescribed exam.",
            "Huddle sheet read aloud before the first patient. It quotes the physician order and the schedule entry for one case.",
            "Huddle note: array coil is on the table.",
            "Metal screen was completed earlier.",
            "Quoted physician order",
            "Requisition id {order_number}",
            "Quoted date {order_date}",
            "Spoken name {doctor}, MD",
            ("Quoted region: ", "Quoted contrast: ", "Quoted side: "),
            "Quoted schedule entry",
            "Entry date {exam_date}",
            ("Listed region: ", "Listed contrast: ", "Listed side: "),
            "Morning draw posted to the chart: eGFR {egfr}",
            "End of huddle sheet.",
            ("header", "order", "lab", "sched", "footer"),
        ),
    ]


def render(spec, ctx, digest):
    if spec["inline"]:
        order_fields = [" / ".join((ctx["o_region"], ctx["o_contrast"], ctx["o_lat"]))]
        sched_fields = [" / ".join((ctx["s_lat"], ctx["s_region"], ctx["s_contrast"]))]
    else:
        order_fields = shuffle_lines(
            list(zip(spec["o_labels"], (ctx["o_region"], ctx["o_contrast"], ctx["o_lat"]))),
            digest,
            14,
        )
        sched_fields = shuffle_lines(
            list(zip(spec["s_labels"], (ctx["s_region"], ctx["s_contrast"], ctx["s_lat"]))),
            digest,
            18,
        )
    auth = [ctx["sig_line"], ctx["ind_line"]]
    if not ctx["sig_first"]:
        auth.reverse()
    auth_before = digest[24] % 2 == 0
    order_lines = [spec["order_title"].format(**ctx)]
    order_lines.extend(line.format(**ctx) for line in spec["order_meta"])
    if auth_before:
        order_lines.extend(auth)
    order_lines.extend(order_fields)
    if not auth_before:
        order_lines.extend(auth)
    sched_lines = [spec["sched_title"].format(**ctx)]
    sched_lines.extend(line.format(**ctx) for line in spec["sched_meta"])
    sched_lines.extend(sched_fields)
    blocks = {
        "header": [line.format(**ctx) for line in spec["header"]],
        "order": order_lines,
        "sched": sched_lines,
        "lab": [spec["lab"].format(**ctx)],
        "footer": [line.format(**ctx) for line in spec["footer"]],
    }
    parts = []
    for name in spec["sections"]:
        if parts:
            parts.append("")
        parts.extend(blocks[name])
    return "\n".join(parts)


def assert_phrases(text, placed):
    expected = {}
    for phrase in placed:
        expected[phrase] = expected.get(phrase, 0) + 1
    for phrase, count in expected.items():
        got = count_phrase(text, phrase)
        if got != count:
            die(f"phrase {phrase!r} count {got} != {count}")
    chosen = set(expected)
    for table in TABLES:
        for phrases in table.values():
            for phrase in phrases:
                if phrase in chosen:
                    continue
                if count_phrase(text, phrase):
                    die(f"unexpected phrase {phrase!r}")


def make_row(seed, i, used):
    sig, ind, o_reg, o_con, o_lat, s_reg, s_con, s_lat, band, mode = SCENARIOS[i % len(SCENARIOS)]
    digest = sha(seed, i)
    order_date, exam_date = make_dates(seed, i, mode)
    egfr = pick_egfr(seed, i, band, order_date + " " + exam_date)
    order_number = pick_order_number(seed, i, [str(egfr)], used)
    used.add(order_number)
    o_region_cue = cue_for(REGION_CUES, o_reg, digest, 2, None)
    s_region_cue = cue_for(REGION_CUES, s_reg, digest, 5, o_region_cue if s_reg == o_reg else None)
    o_contrast_cue = cue_for(CONTRAST_CUES, o_con, digest, 3, None)
    s_contrast_cue = cue_for(CONTRAST_CUES, s_con, digest, 6, o_contrast_cue if s_con == o_con else None)
    o_lat_cue = cue_for(LAT_CUES, o_lat, digest, 4, None)
    s_lat_cue = cue_for(LAT_CUES, s_lat, digest, 7, o_lat_cue if s_lat == o_lat else None)
    sig_cue = pick(SIG_CUES[sig], digest, 0)
    ind_cue = pick(IND_CUES[ind], digest, 1)
    site_i = digest[10] % len(SITES)
    clinic_i = digest[11] % len(SITES)
    if clinic_i == site_i:
        clinic_i = (clinic_i + 1) % len(SITES)
    doctor = pick(DOCTORS, digest, 8)
    ctx = {
        "site": SITES[site_i],
        "clinic": SITES[clinic_i],
        "patient": pick(PATIENTS, digest, 9),
        "doctor": doctor,
        "order_number": order_number,
        "order_date": order_date,
        "exam_date": exam_date,
        "egfr": egfr,
        "note": pick(NOTES, digest, 12),
        "priority": pick(PRIORITIES, digest, 13),
        "mark": MARKS[i % len(MARKS)],
        "o_region": o_region_cue,
        "o_contrast": o_contrast_cue,
        "o_lat": o_lat_cue,
        "s_region": s_region_cue,
        "s_contrast": s_contrast_cue,
        "s_lat": s_lat_cue,
        "sig_line": render_sig(sig_cue, doctor),
        "ind_line": ind_cue,
        "sig_first": digest[22] % 2 == 0,
    }
    text = render(specs()[i % 10], ctx, digest)
    placed = [
        o_region_cue,
        o_contrast_cue,
        o_lat_cue,
        s_region_cue,
        s_contrast_cue,
        s_lat_cue,
        sig_cue,
        ind_cue,
    ]
    assert_phrases(text, placed)
    if text.count(order_number) != 1:
        die("order number count")
    if order_date not in text or exam_date not in text:
        die("dates")
    if digit_runs(text).count(str(egfr)) != 1:
        die("egfr runs")
    for bad in (
        "no_contrast",
        "with_contrast",
        "cervical_spine",
        "lumbar_spine",
        "not_applicable",
        "not_stated",
        "ordered_region",
        "scheduled_region",
    ):
        if bad in text:
            die(bad)
    facts = {
        "order_number": order_number,
        "order_date": order_date,
        "exam_date": exam_date,
        "signature": sig,
        "indication": ind,
        "ordered_region": o_reg,
        "ordered_contrast": o_con,
        "ordered_laterality": o_lat,
        "scheduled_region": s_reg,
        "scheduled_contrast": s_con,
        "scheduled_laterality": s_lat,
        "egfr": egfr,
    }
    return {
        "id": f"v-t854-{i:02d}",
        "sample_no": 854,
        "input": text,
        "facts": facts,
    }


def fold_ws(text):
    return " ".join(text.lower().split())


def fold_runs(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append("0")
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(text[i])
            i += 1
    return "".join(out).strip()


def check_rows(rows):
    seen_id = set()
    seen_input = set()
    variety = {}
    enums = {key: set() for key in (
        "signature", "indication", "ordered_region", "ordered_contrast", "ordered_laterality",
        "scheduled_region", "scheduled_contrast", "scheduled_laterality",
    )}
    tables = {
        "signature": SIG_CUES,
        "indication": IND_CUES,
        "ordered_region": REGION_CUES,
        "ordered_contrast": CONTRAST_CUES,
        "ordered_laterality": LAT_CUES,
        "scheduled_region": REGION_CUES,
        "scheduled_contrast": CONTRAST_CUES,
        "scheduled_laterality": LAT_CUES,
    }
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            die("keys")
        if "expected" in row or "expected" in row["facts"]:
            die("extra key")
        ident = row["id"]
        if not ident.startswith("v-"):
            die("id prefix")
        rest = ident[2:]
        if not (1 <= len(rest) <= 40) or any(not (ch.isalnum() or ch == "-") for ch in rest):
            die("id shape")
        if ident in seen_id:
            die("dup id")
        seen_id.add(ident)
        if row["sample_no"] != 854:
            die("sample")
        facts = row["facts"]
        if list(facts) != REQUIRED:
            die("fact keys")
        for key in REQUIRED:
            if key == "egfr":
                if type(facts[key]) is not int:
                    die("egfr type")
            elif not isinstance(facts[key], str) or facts[key].strip() == "":
                die("empty fact")
        for key in enums:
            if facts[key] not in tables[key]:
                die("enum " + key)
            enums[key].add(facts[key])
        folded = fold_ws(row["input"])
        if folded in seen_input:
            die("dup input")
        seen_input.add(folded)
        variety_key = fold_runs(row["input"])
        variety[variety_key] = variety.get(variety_key, 0) + 1
        if len(row["input"]) < 400:
            die("short")
    if len(rows) >= 2 and max(variety.values()) > len(rows) // 2:
        die("variety")
    if len(rows) >= 10:
        for key, values in enums.items():
            if len(values) < 2:
                die("coverage " + key)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 1:
        die("per-task")
    used = set()
    rows = [make_row(args.seed, i, used) for i in range(args.per_task)]
    check_rows(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
