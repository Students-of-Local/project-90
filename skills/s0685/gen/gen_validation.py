"""Blind validation cases for cumulative student-record reviews, family s0685."""

import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 685

WINDOWS = [7, 10, 12, 14, 15, 18, 20, 21, 30, 45, 60, 90]

REQ_CUES = {
    "law": ["required by state law", "state law requires"],
    "district_policy": ["required by district policy", "district policy"],
    "regulation": ["administrative regulation", "required by regulation"],
    "optional": ["optional", "not required"],
}

POOLS = {
    "name": [
        "Mara Ellison", "Jonah Peck", "Celia Voss", "Owen Hart", "Lila Brooks",
        "Nina Cho", "Evan Marlowe", "Sofia Trent", "Hugo Phelps", "Ada Quill",
        "Rita Solano", "Ned Barker", "Pia Montel", "Samir West", "Edie Farrow",
        "Caleb Orth", "Willa Breen", "Theo March", "June Patel", "Ivy Soren",
    ],
    "addr": [
        "412 Larkspur Lane", "88 Harbor Street Apt 4", "15 Cinder Court",
        "903 Willow Bend", "44 North Orchard Road", "270 Mill Street",
        "6 Alder Walk", "118 Pond Road Apt 2", "55 Birch Terrace", "730 Cedar Pass",
    ],
    "phone": [
        "555-0142", "555-0177", "555-0190", "555-0134", "555-0188",
        "555-0160", "555-0126", "555-0194", "555-0118", "555-0155",
    ],
    "imm": [
        "Series complete", "Needs one dose", "Clinic clearance",
        "Exempt marked", "Booster due",
    ],
    "bus": ["West loop", "North loop", "River loop", "Hill loop"],
    "school": [
        "Cedar Glen School", "Northmill Elementary", "Lakebird Elementary",
        "Stonebridge School", "Mill Road School", "Foxhollow Elementary",
    ],
    "allergy": [
        "Peanuts", "Shellfish", "Bee sting", "Latex", "Dust mites", "Strawberries",
    ],
    "lang": ["Spanish", "Arabic", "Vietnamese", "English", "Somali", "Korean"],
    "room": ["Red wing", "Blue wing", "Gold wing", "Green wing"],
    "card": ["LC-4412", "LC-2208", "LC-7781", "LC-9034", "LC-1156", "LC-6620"],
}

KIND = {
    "Legal name": "name",
    "Caregiver name": "name",
    "Pickup person": "name",
    "Home address": "addr",
    "Birth date": "birth",
    "Enrollment date": "enroll",
    "Emergency contact phone": "phone",
    "Household phone": "phone",
    "Immunization record": "imm",
    "Bus route": "bus",
    "Previous school": "school",
    "Allergy note": "allergy",
    "Preferred language": "lang",
    "Homeroom": "room",
    "Library card number": "card",
}

# field, requirement, source_type, mode
PLANS = [
    [
        ("Legal name", "law", "official_document", "mismatch"),
        ("Home address", "district_policy", "family_form", "blank_source"),
        ("Emergency contact phone", "regulation", "family_form", "mismatch"),
        ("Immunization record", "law", "official_document", "match"),
        ("Bus route", "optional", "none", "blank_none"),
    ],
    [
        ("Birth date", "law", "official_document", "blank_source"),
        ("Previous school", "district_policy", "informal_note", "casefold"),
        ("Household phone", "regulation", "none", "file_only"),
    ],
    [
        ("Caregiver name", "district_policy", "family_form", "match"),
        ("Allergy note", "regulation", "informal_note", "blank_source"),
        ("Immunization record", "law", "none", "blank_none"),
        ("Preferred language", "optional", "family_form", "mismatch"),
        ("Homeroom", "optional", "official_document", "match"),
        ("Library card number", "regulation", "family_form", "blank_source"),
    ],
    [
        ("Home address", "regulation", "official_document", "mismatch"),
        ("Legal name", "law", "official_document", "match"),
        ("Caregiver name", "district_policy", "none", "blank_none"),
        ("Pickup person", "optional", "informal_note", "casefold"),
    ],
    [
        ("Birth date", "district_policy", "official_document", "mismatch"),
        ("Emergency contact phone", "law", "family_form", "blank_source"),
        ("Bus route", "regulation", "informal_note", "match"),
    ],
    [
        ("Previous school", "law", "official_document", "mismatch"),
        ("Household phone", "district_policy", "family_form", "mismatch"),
        ("Allergy note", "regulation", "official_document", "blank_source"),
        ("Library card number", "optional", "none", "blank_none"),
        ("Preferred language", "district_policy", "informal_note", "match"),
    ],
    [
        ("Immunization record", "district_policy", "family_form", "mismatch"),
        ("Enrollment date", "law", "official_document", "blank_source"),
        ("Pickup person", "regulation", "none", "blank_none"),
        ("Homeroom", "optional", "informal_note", "mismatch"),
    ],
    [
        ("Legal name", "law", "official_document", "mismatch"),
        ("Home address", "regulation", "family_form", "blank_source"),
    ],
    [
        ("Birth date", "regulation", "official_document", "match"),
        ("Caregiver name", "law", "family_form", "mismatch"),
        ("Emergency contact phone", "district_policy", "informal_note", "blank_source"),
        ("Previous school", "optional", "none", "blank_none"),
        ("Immunization record", "district_policy", "none", "file_only"),
        ("Preferred language", "regulation", "family_form", "match"),
        ("Library card number", "optional", "informal_note", "mismatch"),
    ],
    [
        ("Enrollment date", "district_policy", "official_document", "mismatch"),
        ("Allergy note", "law", "none", "blank_none"),
        ("Household phone", "optional", "family_form", "match"),
        ("Pickup person", "regulation", "informal_note", "blank_source"),
    ],
]

RPLAN = [
    [("new_school", "no_consent"), ("parent_or_guardian", "consent_on_file")],
    [("parent_or_guardian", "consent_on_file"), ("school_official", "no_consent")],
    [("court_order", "no_consent"), ("outside_party", "consent_on_file"), ("new_school", "consent_on_file")],
    [("school_official", "consent_on_file"), ("outside_party", "no_consent")],
    [
        ("outside_party", "no_consent"),
        ("court_order", "consent_on_file"),
        ("parent_or_guardian", "no_consent"),
        ("new_school", "no_consent"),
    ],
    [("parent_or_guardian", "consent_on_file"), ("outside_party", "no_consent")],
    [("school_official", "no_consent"), ("court_order", "consent_on_file"), ("new_school", "no_consent")],
    [("new_school", "consent_on_file"), ("school_official", "no_consent")],
    [("court_order", "consent_on_file"), ("parent_or_guardian", "no_consent")],
    [("school_official", "consent_on_file"), ("outside_party", "no_consent"), ("court_order", "no_consent")],
]

WHO_LINES = {
    "parent_or_guardian": [
        "The request was made by the parent.",
        "The request was made by the legal guardian.",
    ],
    "school_official": [
        "The request was made by the principal.",
        "The request was made by the school counselor.",
        "The request was made by district staff with educational interest.",
    ],
    "new_school": [
        "The student is transferring to a new building, and that building asked.",
        "The enrolling school asked for the records.",
        "The receiving school asked for the records.",
    ],
    "court_order": [
        "Staff clipped a subpoena to this request.",
        "Staff clipped a court order to this request.",
    ],
    "outside_party": [
        "The request came from a tutoring center.",
        "The request came from a relative, not a guardian.",
        "The request came from a community agency.",
        "The request came from an outside organization.",
    ],
}

CONSENT_LINES = {
    "consent_on_file": [
        "Release file shows signed consent on file.",
        "Release file shows consent form received.",
    ],
    "no_consent": [
        "Release file shows no consent form.",
        "Release file shows no consent.",
    ],
}

SUFFIXES = [
    "Transcript copy for the next building",
    "Quarterly grades for the family mailbox",
    "Attendance grid for the front desk",
    "Enrollment history packet",
    "Reading log copy",
    "Math portfolio copy",
    "Art class summary",
    "Health office printout",
    "Spelling scores packet",
    "Field trip roster copy",
    "Classroom award list",
    "Yearbook name check",
    "Science fair packet",
    "Music recital list",
    "Lunch account printout",
]

MARKS = [
    "alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel",
    "india", "juliet", "kilo", "lima", "mike", "november", "oscar", "papa",
    "quebec", "romeo", "sierra", "tango", "uniform", "victor", "whiskey",
    "xray", "yankee", "zulu",
]

ITEM_HEAD = [
    "Cumulative file lines",
    "Jacket grid",
    "Items on the card",
    "Folder section",
    "Binder tabs",
    "Checklist of record lines",
    "What I found in the jacket",
    "Jacket attachments",
    "Cover inventory",
    "Audit lines",
]

REQ_HEAD = [
    "Release log",
    "Outgoing file list",
    "Requests on the desk",
    "Conference release list",
    "Copies asked for",
    "Checklist of releases",
    "Release names on this note",
    "Routing entries",
    "Cover release list",
    "Audit releases",
]

FOOT = [
    "End of memorandum.",
    "End of worksheet.",
    "End of registrar note.",
    "End of conference packet.",
    "End of binder printout.",
    "End of checklist.",
    "End of clerk note.",
    "End of routing slip.",
    "End of cover sheet.",
    "End of audit ticket.",
]

BANNED_TOKENS = [
    "district_policy", "official_document", "family_form", "informal_note",
    "parent_or_guardian", "school_official", "new_school", "outside_party",
    "consent_on_file", "no_consent", "follow_up_days", "file_entry",
    "source_type", "source_value", "source_date", "student_id", "review_date",
]

SRC_CUE_LIST = {
    "official_document": ["birth certificate", "transfer records", "official document"],
    "family_form": ["guardian form", "family update form"],
    "informal_note": ["informal note", "student said", "verbal report", "unsigned sticky note"],
    "none": ["no document received", "none received"],
}


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def digest(self):
        raw = hashlib.sha256(("%s-%s" % (self.seed, self.n)).encode()).digest()
        self.n += 1
        return raw

    def randint(self, lo, hi):
        span = hi - lo + 1
        x = int.from_bytes(self.digest()[:4], "big")
        return lo + (x % span)


def lines(rows):
    return NL.join(rows) + NL


def bounded(text, phrase):
    if not phrase:
        return False
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        end = j + len(phrase)
        left = j == 0 or (not text[j - 1].isalnum())
        right = end == len(text) or (not text[end].isalnum())
        if left and right:
            return True
        start = j + 1


def fold(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            out.append("0")
            i += 1
            while i < n and text[i].isdigit():
                i += 1
        elif ch.isspace():
            out.append(" ")
            i += 1
            while i < n and text[i].isspace():
                i += 1
        else:
            out.append(ch.lower())
            i += 1
    return "".join(out)


def new_date(bag, lo, hi, used):
    for _ in range(200):
        y = bag.randint(lo, hi)
        m = bag.randint(1, 12)
        d = bag.randint(1, 28)
        s = "%04d-%02d-%02d" % (y, m, d)
        if s not in used:
            used.add(s)
            return s
    raise RuntimeError("dates")


def date_on_or_before(bag, review, used):
    y, m, d = [int(p) for p in review.split("-")]
    for _ in range(200):
        yy = bag.randint(2024, y)
        if yy < y:
            mm = bag.randint(1, 12)
            dd = bag.randint(1, 28)
        else:
            mm = bag.randint(1, m)
            if mm < m:
                dd = bag.randint(1, 28)
            else:
                dd = bag.randint(1, d)
        s = "%04d-%02d-%02d" % (yy, mm, dd)
        if s not in used:
            used.add(s)
            return s
    raise RuntimeError("record date")


def take_pool(bag, pool, used):
    for _ in range(80):
        v = pool[bag.randint(0, len(pool) - 1)]
        if v not in used:
            used.add(v)
            return v
    raise RuntimeError("pool")


def take_value(bag, kind, used):
    if kind == "birth":
        return new_date(bag, 2014, 2017, used)
    if kind == "enroll":
        return new_date(bag, 2019, 2023, used)
    return take_pool(bag, POOLS[kind], used)


def src_phrase(src, field, i, j):
    if src == "official_document":
        if field in ("Legal name", "Birth date"):
            options = ["birth certificate", "official document"]
        elif field == "Previous school":
            options = ["transfer records"]
        else:
            options = ["official document"]
        return options[(i + j) % len(options)]
    if src == "family_form":
        options = ["family update form", "guardian form"]
        return options[(i + j) % 2]
    if src == "informal_note":
        options = ["informal note", "unsigned sticky note", "verbal report", "student said"]
        return options[(i + j) % 4]
    if src == "none":
        options = ["no document received", "none received"]
        return options[(i + j) % 2]
    raise RuntimeError("src")


def header_text(style, sid, review, days):
    window = str(days)
    if style == 0:
        return lines([
            "HARBOR BEND DISTRICT",
            "Maple Hall Elementary",
            "Records office memorandum",
            "",
            "Pupil jacket " + sid,
            "Review opened " + review,
            "Family return window " + window,
            "",
            "Maintain accurate and complete student records as required by laws.",
            "Correct any folder line that disagrees with a newer paper, and fill every empty line a rule still demands.",
            "Check each release request before records leave the building.",
        ])
    if style == 1:
        return lines([
            "QUARRY LANE DISTRICT",
            "Ridgeview Elementary",
            "Cumulative worksheet",
            "",
            "Worksheet date " + review,
            "Student ID " + sid,
            "Handbook count for sending items back: " + window,
            "",
            "Keep the folder accurate under district policies and fill gaps so the folder is complete.",
        ])
    if style == 2:
        return lines([
            "From the registrar at Clover Street School",
            "Clover Street District",
            "",
            "Return window code " + window,
            "Note date " + review,
            "Jacket number " + sid,
            "",
            "Keep the folder complete under administrative regulations, and accurate where papers disagree.",
            "The notes below are the cumulative card and the intake tray.",
        ])
    if style == 3:
        return lines([
            "LOWELL FALLS DISTRICT",
            "Brookside Elementary conference packet",
            "",
            "File number " + sid,
            "Office calendar count " + window,
            "Conference date " + review,
            "",
            "Use the packet to keep student records accurate and complete before the family meeting.",
        ])
    if style == 4:
        return lines([
            "BRIAR COUNTY DISTRICT",
            "Fairday Elementary binder printout",
            "",
            "Print date " + review,
            "Missing-item window " + window,
            "Cumulative number " + sid,
            "",
            "Fix any line that is not accurate. Fill any required line that is not complete.",
        ])
    if style == 5:
        return lines([
            "ELM STREET DISTRICT",
            "Classroom records checklist",
            "",
            "Records number " + sid,
            "Checklist date " + review,
            "Disputed-item window " + window,
            "",
            "Accurate lines stay so the file stays complete. Empty lines a rule still demands get filled.",
        ])
    if style == 6:
        return lines([
            "Clerk note, Cold Spring District, Pine Knot Elementary",
            "",
            "Pupil number " + sid,
            "Send-back count " + window,
            "Note written " + review,
            "",
            "I pulled the cumulative jacket and the intake stack so the classroom file can stay accurate and complete.",
        ])
    if style == 7:
        return lines([
            "AMBER FIELD DISTRICT",
            "Routing slip for the cumulative jacket",
            "",
            "Slip date " + review,
            "ID on the tab " + sid,
            "Family reply count " + window,
            "",
            "Route this jacket only after the lines and the release list have been read, so the records stay accurate and complete.",
        ])
    if style == 8:
        return lines([
            "MILLBRIDGE DISTRICT",
            "Cover sheet for the classroom cumulative file",
            "",
            "Window printed in the handbook: " + window,
            "Cover date " + review,
            "Cover ID " + sid,
            "",
            "The cover sits on the folder, the intake papers, and the release list.",
            "Keep the folder accurate and complete.",
        ])
    if style == 9:
        return lines([
            "PINE KNOT DISTRICT audit ticket",
            "Nightly cumulative-file audit",
            "",
            "Audit ID " + sid,
            "Policy count on the cover: " + window,
            "Audit date " + review,
            "",
            "Audit the jacket for accurate entries and for complete required lines.",
        ])
    raise RuntimeError("style")


def item_text(style, it):
    field = it["field"]
    rule = it["rule"]
    file_entry = it["file_entry"]
    file_date = it["file_entry_date"]
    src = it["src_cue"]
    sval = it["source_value"]
    sdate = it["source_date"]
    if style == 0:
        return lines([
            "Line name: " + field,
            "Rule stamp: " + rule,
            "Folder shows: " + file_entry,
            "Entered on: " + file_date,
            "Paper in the tray: " + src,
            "Writing on that paper: " + sval,
            "Date on that paper: " + sdate,
        ])
    if style == 1:
        return lines([
            "Row " + field,
            "stamp: " + rule,
            "in folder: " + file_entry,
            "folder written: " + file_date,
            "tray holds: " + src,
            "tray writing: " + sval,
            "tray written: " + sdate,
        ])
    if style == 2:
        return (
            "For " + field + ", the stamp on the card is " + rule + ". "
            + "The card shows " + file_entry + " and was written " + file_date + ". "
            + "The tray identifies " + src + " and the writing is " + sval
            + " with the date " + sdate + "." + NL
        )
    if style == 3:
        return lines([
            field + " -- stamp: " + rule,
            "Folder copy " + file_entry + " written " + file_date,
            "Tray copy " + src + " / " + sval + " / " + sdate,
        ])
    if style == 4:
        return lines([
            "TAB " + field,
            "RULE " + rule,
            "FOLDER " + file_entry,
            "WHEN " + file_date,
            "TRAY " + src,
            "SAYS " + sval,
            "SIGNED " + sdate,
        ])
    if style == 5:
        return lines([
            "[ ] " + field,
            "    rule stamp: " + rule,
            "    in the folder: " + file_entry,
            "    folder date: " + file_date,
            "    paper type: " + src,
            "    written on the paper: " + sval,
            "    paper date: " + sdate,
        ])
    if style == 6:
        return (
            "Under the tab " + field + ", the folder shows " + file_entry
            + " and the entry was made " + file_date + ". The stamp says " + rule
            + ". What arrived is " + src + ", reading " + sval + ", dated " + sdate + "." + NL
        )
    if style == 7:
        return lines([
            "* " + field,
            "  - binding: " + rule,
            "  - card entry: " + file_entry,
            "  - card dated: " + file_date,
            "  - mail class: " + src,
            "  - mail text: " + sval,
            "  - mail dated: " + sdate,
        ])
    if style == 8:
        return lines([
            "Tab title " + field,
            "Kept because " + rule,
            "Card shows " + file_entry,
            "Card written " + file_date,
            "Mail slot " + src,
            "Mail text " + sval,
            "Mail dated " + sdate,
        ])
    if style == 9:
        return lines([
            "field> " + field,
            "rule> " + rule,
            "recorded> " + file_entry,
            "recorded-on> " + file_date,
            "arrived> " + src,
            "arrived-as> " + sval,
            "arrived-on> " + sdate,
        ])
    raise RuntimeError("style")


def request_text(style, label, who_line, consent_line):
    if style == 0:
        return lines(["Request: " + label, who_line, consent_line])
    if style == 1:
        return lines(["OUT " + label, who_line, consent_line])
    if style == 2:
        return "Please log " + label + ". " + who_line + " " + consent_line + NL
    if style == 3:
        return lines([label, who_line, consent_line])
    if style == 4:
        return lines(["ASK " + label, who_line, consent_line])
    if style == 5:
        return lines(["[ ] " + label, "    " + who_line, "    " + consent_line])
    if style == 6:
        return "Someone asked under " + label + ". " + who_line + " " + consent_line + NL
    if style == 7:
        return lines(["Route " + label, who_line, consent_line])
    if style == 8:
        return lines(["Listed " + label, who_line, consent_line])
    if style == 9:
        return lines(["release> " + label, who_line, consent_line])
    raise RuntimeError("style")


def mark_word(i):
    if i < 26:
        return MARKS[i]
    return MARKS[i % 26] + " " + MARKS[(i // 26) % 26]


def render(style, i, sid, review, days, items, reqs):
    parts = [header_text(style, sid, review, days), NL]
    item_block = [ITEM_HEAD[style] + NL]
    for it in items:
        item_block.append(item_text(style, it))
        item_block.append(NL)
    req_block = [REQ_HEAD[style] + NL]
    for req in reqs:
        req_block.append(request_text(style, req["label"], req["who_line"], req["consent_line"]))
        req_block.append(NL)
    if style in (2, 5, 8):
        parts.extend(req_block)
        parts.append(NL)
        parts.extend(item_block)
    else:
        parts.extend(item_block)
        parts.append(NL)
        parts.extend(req_block)
    parts.append(FOOT[style] + NL)
    parts.append("Control word " + mark_word(i) + "." + NL)
    return "".join(parts)


def build_item(spec, bag, used, review, i, j):
    field, req, src, mode = spec
    if src == "none" and mode not in ("blank_none", "file_only"):
        raise RuntimeError("bad none mode")
    if src != "none" and mode in ("blank_none", "file_only"):
        raise RuntimeError("bad source mode")
    rule = REQ_CUES[req][(i + j) % len(REQ_CUES[req])]
    cue = src_phrase(src, field, i, j)
    kind = KIND[field]
    file_entry = "[blank]"
    file_date = "[blank]"
    source_value = "[none]"
    source_date = "[none]"
    if mode == "blank_none":
        pass
    elif mode == "file_only":
        file_entry = take_value(bag, kind, used)
        file_date = date_on_or_before(bag, review, used)
    elif mode == "blank_source":
        source_value = take_value(bag, kind, used)
        source_date = date_on_or_before(bag, review, used)
    elif mode == "match":
        v = take_value(bag, kind, used)
        file_entry = v
        source_value = v
        file_date = date_on_or_before(bag, review, used)
        source_date = date_on_or_before(bag, review, used)
    elif mode == "mismatch":
        file_entry = take_value(bag, kind, used)
        source_value = take_value(bag, kind, used)
        file_date = date_on_or_before(bag, review, used)
        source_date = date_on_or_before(bag, review, used)
    elif mode == "casefold":
        v = take_value(bag, kind, used)
        low = v.lower()
        if low == v or low in used:
            raise RuntimeError("casefold")
        used.add(low)
        file_entry = v
        source_value = low
        file_date = date_on_or_before(bag, review, used)
        source_date = date_on_or_before(bag, review, used)
    else:
        raise RuntimeError("mode")
    fact = {
        "field": field,
        "requirement": req,
        "file_entry": file_entry,
        "file_entry_date": file_date,
        "source_type": src,
        "source_value": source_value,
        "source_date": source_date,
    }
    view = {
        "field": field,
        "rule": rule,
        "file_entry": file_entry,
        "file_entry_date": file_date,
        "src_cue": cue,
        "source_value": source_value,
        "source_date": source_date,
    }
    return fact, view


def build_request(pair, i, j, used):
    who, consent = pair
    who_line = WHO_LINES[who][(i + j) % len(WHO_LINES[who])]
    consent_line = CONSENT_LINES[consent][(i + 2 * j) % len(CONSENT_LINES[consent])]
    suffix = SUFFIXES[(i * 5 + j) % len(SUFFIXES)]
    number = 1 + ((i * 4 + j) % 9)
    label = "R-" + str(number) + " " + suffix
    if label in used:
        label = label + " copy " + MARKS[(i + j) % 26]
    used.add(label)
    fact = {
        "request_label": label,
        "requester": who,
        "consent": consent,
    }
    view = {
        "label": label,
        "who_line": who_line,
        "consent_line": consent_line,
    }
    return fact, view


def make_sid(bag, used):
    for _ in range(30):
        if bag.randint(0, 1) == 0:
            sid = str(bag.randint(10000, 99999)) + "-" + chr(ord("A") + bag.randint(0, 25))
        else:
            sid = str(bag.randint(10, 99)) + "-" + str(bag.randint(1000, 9999))
        if sid not in used:
            used.add(sid)
            return sid
    raise RuntimeError("sid")


def build_row(seed, i, bag):
    style = i % 10
    plan = PLANS[i % len(PLANS)]
    rplan = RPLAN[i % len(RPLAN)]
    used = set()
    days = WINDOWS[(i + bag.randint(0, len(WINDOWS) - 1)) % len(WINDOWS)]
    sid = make_sid(bag, used)
    review = new_date(bag, 2025, 2026, used)
    facts_items = []
    view_items = []
    for j, spec in enumerate(plan):
        fact, view = build_item(spec, bag, used, review, i, j)
        facts_items.append(fact)
        view_items.append(view)
    facts_reqs = []
    view_reqs = []
    for j, pair in enumerate(rplan):
        fact, view = build_request(pair, i, j, used)
        facts_reqs.append(fact)
        view_reqs.append(view)
    text = render(style, i, sid, review, days, view_items, view_reqs)
    if header_text(style, sid, review, days) not in text:
        raise RuntimeError("header missing")
    for it in view_items:
        if item_text(style, it) not in text:
            raise RuntimeError("item missing")
        if not bounded(text, it["rule"]) or not bounded(text, it["src_cue"]):
            raise RuntimeError("cue missing")
    for req in view_reqs:
        if request_text(style, req["label"], req["who_line"], req["consent_line"]) not in text:
            raise RuntimeError("request missing")
    facts = {
        "student_id": sid,
        "review_date": review,
        "follow_up_days": days,
        "items": facts_items,
        "requests": facts_reqs,
    }
    ident = "v-t685-%02d-%s" % (i, bag.digest().hex()[:8])
    return {
        "id": ident,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def check_phrase(text, phrase, label):
    if not isinstance(phrase, str) or phrase.strip() == "" or phrase != phrase.strip():
        raise RuntimeError("empty " + label)
    if not bounded(text, phrase):
        raise RuntimeError("missing " + label)


def check_row(row):
    if "expected" in row or "expected" in row["facts"]:
        raise RuntimeError("expected")
    ident = row["id"]
    if not ident.startswith("v-"):
        raise RuntimeError("id")
    rest = ident[2:]
    if not (1 <= len(rest) <= 40):
        raise RuntimeError("id len")
    for ch in rest:
        if not (ch.isalnum() or ch == "-"):
            raise RuntimeError("id char")
    text = row["input"]
    if not isinstance(text, str) or text.strip() == "":
        raise RuntimeError("input")
    for token in BANNED_TOKENS:
        if token in text:
            raise RuntimeError("token")
    if bounded(text.lower(), "days"):
        raise RuntimeError("days")
    facts = row["facts"]
    keys = ["student_id", "review_date", "follow_up_days", "items", "requests"]
    if list(facts.keys()) != keys:
        raise RuntimeError("fact keys")
    check_phrase(text, facts["student_id"], "sid")
    check_phrase(text, facts["review_date"], "review")
    if not isinstance(facts["follow_up_days"], int) or isinstance(facts["follow_up_days"], bool):
        raise RuntimeError("days type")
    if not bounded(text, str(facts["follow_up_days"])):
        raise RuntimeError("window")
    if len(facts["items"]) < 1 or len(facts["requests"]) < 1:
        raise RuntimeError("lists")
    item_keys = [
        "field", "requirement", "file_entry", "file_entry_date",
        "source_type", "source_value", "source_date",
    ]
    for it in facts["items"]:
        if list(it.keys()) != item_keys:
            raise RuntimeError("item keys")
        if it["requirement"] not in REQ_CUES or it["source_type"] not in SRC_CUE_LIST:
            raise RuntimeError("enum")
        for key in ("field", "file_entry", "file_entry_date", "source_value", "source_date"):
            check_phrase(text, it[key], key)
        if not any(bounded(text, cue) for cue in REQ_CUES[it["requirement"]]):
            raise RuntimeError("req cue")
        if not any(bounded(text, cue) for cue in SRC_CUE_LIST[it["source_type"]]):
            raise RuntimeError("src cue")
        if it["file_entry"] == "[blank]" and it["file_entry_date"] != "[blank]":
            raise RuntimeError("blank date")
        if it["source_type"] == "none":
            if it["source_value"] != "[none]" or it["source_date"] != "[none]":
                raise RuntimeError("none source")
        else:
            if it["source_value"] in ("[none]", "[blank]") or it["source_date"] in ("[none]", "[blank]"):
                raise RuntimeError("source placeholder")
    req_keys = ["request_label", "requester", "consent"]
    for req in facts["requests"]:
        if list(req.keys()) != req_keys:
            raise RuntimeError("req keys")
        if req["requester"] not in WHO_LINES or req["consent"] not in CONSENT_LINES:
            raise RuntimeError("req enum")
        check_phrase(text, req["request_label"], "label")
        if not any(bounded(text, line) for line in WHO_LINES[req["requester"]]):
            raise RuntimeError("who")
        if not any(bounded(text, line) for line in CONSENT_LINES[req["consent"]]):
            raise RuntimeError("consent")


def coverage_ok(rows):
    reqs = set()
    srcs = set()
    whos = set()
    cons = set()
    saw_blank = False
    saw_diff = False
    for row in rows:
        for it in row["facts"]["items"]:
            reqs.add(it["requirement"])
            srcs.add(it["source_type"])
            if it["file_entry"] == "[blank]" and it["requirement"] != "optional":
                saw_blank = True
            if (
                it["file_entry"] != "[blank]"
                and it["source_value"] != "[none]"
                and it["file_entry"] != it["source_value"]
            ):
                saw_diff = True
        for req in row["facts"]["requests"]:
            whos.add(req["requester"])
            cons.add(req["consent"])
    if len(reqs) < 2 or len(srcs) < 2 or len(whos) < 2 or len(cons) < 2:
        raise RuntimeError("enum variety")
    if not saw_blank or not saw_diff:
        raise RuntimeError("task cover")
    if "law" not in reqs or "district_policy" not in reqs or "regulation" not in reqs:
        raise RuntimeError("authority cover")
    if len(rows) >= 10:
        if reqs != set(REQ_CUES):
            raise RuntimeError("req cover")
        if srcs != set(SRC_CUE_LIST):
            raise RuntimeError("src cover")
        if whos != set(WHO_LINES) or cons != set(CONSENT_LINES):
            raise RuntimeError("request cover")


def build_rows(seed, n):
    bag = Bag(seed)
    rows = []
    seen_id = set()
    seen_raw = set()
    seen_fold = set()
    for i in range(n):
        row = build_row(seed, i, bag)
        check_row(row)
        folded = fold(row["input"])
        raw = " ".join(row["input"].lower().split())
        if row["id"] in seen_id or raw in seen_raw or folded in seen_fold:
            raise RuntimeError("dup")
        seen_id.add(row["id"])
        seen_raw.add(raw)
        seen_fold.add(folded)
        rows.append(row)
    if n:
        coverage_ok(rows)
        counts = {}
        for row in rows:
            key = fold(row["input"])
            counts[key] = counts.get(key, 0) + 1
        if max(counts.values()) > n / 2:
            raise RuntimeError("wording")
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    rows = build_rows(args.seed, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == "__main__":
    main(sys.argv[1:])
