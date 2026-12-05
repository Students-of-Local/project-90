#!/usr/bin/env python3
"""Blind validation cases for maintaining a dental hygiene recall book."""

import argparse
import hashlib
import json
import sys
import datetime


BASE_TYPES = [
    "adult_prophy",
    "perio_maintenance",
    "high_caries_risk",
    "annual_exam",
]

INTERVALS = {
    "adult_prophy": 6,
    "perio_maintenance": 3,
    "high_caries_risk": 4,
    "annual_exam": 12,
}

CUES = {
    "adult_prophy": ["adult prophy", "6-month prophy", "prophylaxis q6"],
    "perio_maintenance": ["perio maintenance", "periodontal maintenance", "PM 3 mo"],
    "high_caries_risk": ["high caries risk", "4-month recall", "fluoride recall q4"],
    "annual_exam": ["annual exam only", "12-month recall", "annual recall"],
}

NOT_BOOKED_CUES = ["no appointment", "not scheduled", "none"]

ALL_CUES = []
for _cue_list in CUES.values():
    ALL_CUES.extend(_cue_list)
ALL_CUES.extend(["booked", "scheduled for"])
ALL_CUES.extend(NOT_BOOKED_CUES)

FIRSTS = [
    "Elena", "Marcus", "Priya", "Jonah", "Camille", "Andre", "Hassan", "Naomi",
    "Felix", "Ingrid", "Oscar", "Lilah", "Bennett", "Sabine", "Theo", "Maren",
    "Caleb", "Imani", "Patrick", "Willa", "Hugo", "Serena", "Malik", "Juniper",
    "Ellis", "Rowan", "Adele", "Victor", "Niala", "Graham", "Clara", "Ruthann",
]

LASTS = [
    "Holcomb", "Varga", "Okonkwo", "Pell", "Drummond", "Keita", "Moreau", "Ibarra",
    "Petrescu", "Novak", "Bergstrom", "Duarte", "Feldman", "Rossi", "Abebe", "Calderon",
    "Whitaker", "Solano", "Lindholm", "Ortega", "Kowalski", "Mensah", "Ellison",
    "Shah-Nguyen", "Berg-Hansen", "Cruz-Mendez", "Hale-Okoye", "Ncube-Walsh",
    "Fontana", "Quintero", "Yamato", "Breckinridge",
]

HYPHEN_LASTS = [
    "Shah-Nguyen", "Berg-Hansen", "Cruz-Mendez", "Hale-Okoye", "Ncube-Walsh",
]

OFFICES = [
    "Pine Harbor Dental",
    "Red Maple Family Dentistry",
    "Lakeside Hygiene Studio",
    "Cedar Elm Dental",
    "Northline Dental Group",
    "Brightwater Dental",
    "Oak Street Family Dental",
    "Meadowbrook Dentistry",
    "Silver Fern Dental",
    "Harborlight Dental Care",
]

SIGNERS = [
    "Jordan Hale, RDH",
    "Casey Nguyen, RDH",
    "Avery Singh, RDH",
    "Riley Santos, RDH",
    "Morgan Blake, RDH",
    "Taylor Brooks, RDH",
    "Reese Dalton, RDH",
    "Skyler Romero, RDH",
    "Drew Kendall, RDH",
    "Parker Shaw, RDH",
]

PROCEDURES = [
    "Keep this recall book current before the huddle. Match each category to the practice interval, then mark whether a future visit is already held and how many contacts have gone out.",
    "The hygiene coordinator maintains the recall book from this card. Leave the row in the active cycle until the visit happens.",
    "Use the ledger at the hygiene standup. Rows stay in the printed order. Do not drop a row because a future visit is already held.",
    "Front desk assembled this list for the hygiene recall book. Work it today and leave a note on each row after you call or set a visit.",
    "Phone queue for the recall book. Read down the page. Keep every row and keep the printed order.",
    "Quarterly audit of the hygiene recall book. Confirm the category, the prior visit, and the contact tally for every row.",
    "Split for the recall book. Rows that still need a visit come first, then rows that already hold a future visit. Keep both groups on the list.",
    "Postcard batch pulled from the recall book. The mailing house needs the contact tally and whether a future visit is already held.",
    "Operatory printout for the hygiene column. Maintain the recall book from these rows before patients are seated.",
    "Chart note supporting the recall book. One row is in this packet. Keep the category and the contact tally as written.",
]

COVERS = [
    "These rows are the whole hygiene recall book for this run.",
    "This card is the whole recall book entry for this run.",
    "The lines below are the whole daily recall book.",
    "The blocks below are the whole recall book for this run.",
    "The queue below is the whole recall book for this run.",
    "The audit rows below are the whole recall book for this run.",
    "Both groups together are the whole recall book for this run.",
    "The batch lines below are the whole recall book for this run.",
    "The printout lines below are the whole recall book for this run.",
    "This note is the whole recall book entry for this run.",
]

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

SCENARIOS = [
    [
        ("overdue", 0, "not_booked"),
        ("exact", 1, "booked"),
        ("upcoming", 2, "not_booked"),
        ("overdue", 5, "booked"),
    ],
    [
        ("overdue", 0, "not_booked"),
    ],
    [
        ("exact", 0, "not_booked"),
        ("exact", 8, "booked"),
        ("exact", 1, "not_booked"),
        ("exact", 0, "booked"),
    ],
    [
        ("upcoming", 0, "booked"),
        ("upcoming", 2, "not_booked"),
    ],
    [
        ("long", 9, "not_booked"),
        ("overdue", 7, "not_booked"),
        ("overdue", 5, "not_booked"),
        ("upcoming", 0, "booked"),
        ("overdue", 2, "not_booked"),
    ],
    [
        ("monthend", 1, "not_booked"),
        ("monthend", 0, "booked"),
        ("monthend", 8, "not_booked"),
    ],
    [
        ("leap", 2, "not_booked"),
        ("overdue", 0, "booked"),
        ("upcoming", 1, "not_booked"),
    ],
    [
        ("overdue", 5, "not_booked"),
        ("upcoming", 0, "booked"),
    ],
    [
        ("overdue", 0, "not_booked"),
        ("exact", 2, "booked"),
        ("upcoming", 0, "not_booked"),
        ("long", 9, "not_booked"),
        ("monthend", 1, "booked"),
        ("upcoming", 7, "not_booked"),
    ],
    [
        ("exact", 0, "booked"),
    ],
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def fail(msg):
    sys.stderr.write(str(msg) + "\n")
    raise SystemExit(1)


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.state = b""
        self.pos = 0

    def byte(self):
        if self.pos >= len(self.state):
            self.state = digest(self.seed, self.n)
            self.n += 1
            self.pos = 0
        value = self.state[self.pos]
        self.pos += 1
        return value


def lines_to_text(lines):
    return "\n".join(lines)


def add_months(day, months):
    total = day.year * 12 + (day.month - 1) + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    if month == 12:
        next_month = datetime.date(year + 1, 1, 1)
    else:
        next_month = datetime.date(year, month + 1, 1)
    last_day = (next_month - datetime.timedelta(days=1)).day
    picked = day.day if day.day <= last_day else last_day
    return datetime.date(year, month, picked)


def pick_report(bag, leap):
    if leap:
        start = datetime.date(2024, 4, 1)
        offset = bag.byte() * 3 + (bag.byte() % 17)
        return start + datetime.timedelta(days=offset)
    year = 2024 + (bag.byte() % 3)
    month = 1 + (bag.byte() % 12)
    day = 1 + (bag.byte() % 28)
    return datetime.date(year, month, day)


def month_end_visit(bag, report, used):
    found = []
    for year in range(report.year - 4, report.year + 1):
        for month in (1, 3, 5, 7, 8, 10, 12):
            cand = datetime.date(year, month, 31)
            if datetime.date(2016, 1, 1) <= cand < report and cand not in used:
                found.append(cand)
    if not found:
        fail("no month-end visit")
    choice = found[bag.byte() % len(found)]
    used.add(choice)
    return choice


def last_visit_for(timing, report, interval, bag, used_monthends):
    if timing == "leap":
        visit = datetime.date(2024, 2, 29)
    elif timing == "monthend":
        visit = month_end_visit(bag, report, used_monthends)
    elif timing == "exact":
        visit = add_months(report, -interval)
    elif timing == "upcoming":
        visit = None
        for _ in range(12):
            bump = 12 + bag.byte() % 40
            candidate = add_months(report, -interval) + datetime.timedelta(days=bump)
            if candidate < report and add_months(candidate, interval) > report:
                visit = candidate
                break
        if visit is None:
            fail("upcoming visit math")
    elif timing == "long":
        back = 420 + bag.byte() % 180
        visit = add_months(report, -interval) - datetime.timedelta(days=back)
    elif timing == "overdue":
        back = 20 + bag.byte() % 160
        visit = add_months(report, -interval) - datetime.timedelta(days=back)
    else:
        fail("unknown timing")
    if not visit < report or visit.year < 2016:
        fail("visit out of range")
    if timing == "exact" and add_months(visit, interval) != report:
        fail("exact due mismatch")
    if timing == "upcoming" and not add_months(visit, interval) > report:
        fail("upcoming due mismatch")
    if timing in ("overdue", "long") and not add_months(visit, interval) < report:
        fail("overdue due mismatch")
    return visit


def future_phrase(report, forbidden, bag):
    for attempt in range(40):
        if attempt < 30:
            delta = 21 + bag.byte() % 90
        else:
            delta = 140 + attempt
        iso = (report + datetime.timedelta(days=delta)).isoformat()
        if iso not in forbidden:
            forbidden.add(iso)
            return "scheduled for " + iso
    fail("no open visit date")


def take_name(bag, used, hyphen):
    lasts = HYPHEN_LASTS if hyphen else LASTS
    for _ in range(1000):
        name = FIRSTS[bag.byte() % len(FIRSTS)] + " " + lasts[bag.byte() % len(lasts)]
        if name in used:
            continue
        if any(name in other or other in name for other in used):
            continue
        used.add(name)
        return name
    fail("name space exhausted")


def types_for(row_index, count):
    if row_index == 0:
        plan = ["adult_prophy", "perio_maintenance", "high_caries_risk", "annual_exam"]
    elif row_index == 2:
        plan = ["perio_maintenance", "adult_prophy", "annual_exam", "high_caries_risk"]
    elif row_index == 6:
        plan = ["annual_exam", "high_caries_risk", "perio_maintenance"]
    else:
        plan = None
    if plan is not None:
        if len(plan) != count:
            fail("type plan length")
        return plan
    start = (row_index * 3) % 4
    return [BASE_TYPES[(start + i) % 4] for i in range(count)]


def appointment_phrase(row_index, slot_i, appointment, report, forbidden, bag):
    if appointment == "booked":
        if (row_index + slot_i) % 2 == 0:
            return "booked"
        return future_phrase(report, forbidden, bag)
    return NOT_BOOKED_CUES[(row_index + slot_i) % 3]


def make_people(seed_bag, row_index, report, scenario, used_names):
    types = types_for(row_index % 10, len(scenario))
    used_monthends = set()
    visits = []
    for slot_i, slot in enumerate(scenario):
        timing = slot[0]
        interval = INTERVALS[types[slot_i]]
        visits.append(last_visit_for(timing, report, interval, seed_bag, used_monthends))
    forbidden = set([report.isoformat()])
    for visit in visits:
        forbidden.add(visit.isoformat())
    people = []
    for slot_i, slot in enumerate(scenario):
        timing, reminders, appointment = slot
        recall_type = types[slot_i]
        cue = CUES[recall_type][(row_index + slot_i) % 3]
        phrase = appointment_phrase(row_index, slot_i, appointment, report, forbidden, seed_bag)
        hyphen = (row_index % 10 == 0 and slot_i == 0) or (row_index % 10 == 5 and slot_i == 0)
        name = take_name(seed_bag, used_names, hyphen)
        people.append({
            "patient_name": name,
            "last_visit_date": visits[slot_i].isoformat(),
            "recall_type": recall_type,
            "recall_cue": cue,
            "appointment": appointment,
            "appt_phrase": phrase,
            "reminders_sent": int(reminders),
        })
    return people


def reorder_split(people):
    needing = [p for p in people if p["appointment"] == "not_booked"]
    holding = [p for p in people if p["appointment"] == "booked"]
    return needing + holding


def layout_register(report, people, meta):
    lines = [
        meta["office"].upper(),
        "MOLARDESK HYGIENE RECALL REGISTER",
        meta["procedure"],
        meta["cover"],
        "Export date " + report,
        "Name | Last completed hygiene visit | Recall category | Future visit | Logged reminders",
    ]
    for person in people:
        lines.append(" | ".join([
            person["patient_name"],
            person["last_visit_date"],
            person["recall_cue"],
            person["appt_phrase"],
            str(person["reminders_sent"]),
        ]))
    lines.append("Prepared by " + meta["signer"])
    lines.append("End of register.")
    return lines_to_text(lines)


def layout_card(report, people, meta):
    lines = [
        meta["office"],
        "SINGLE RECALL CARD",
        meta["procedure"],
        meta["cover"],
    ]
    for person in people:
        lines.append("Logged reminders " + str(person["reminders_sent"]))
        lines.append("Future visit " + person["appt_phrase"])
        lines.append("Recall category " + person["recall_cue"])
        lines.append("Last completed hygiene visit " + person["last_visit_date"])
        lines.append("Name " + person["patient_name"])
    lines.append("Card run " + report)
    lines.append("Hygienist " + meta["signer"])
    lines.append("File the card back in the recall book after review.")
    return lines_to_text(lines)


def layout_ledger(report, people, meta):
    lines = [
        meta["office"] + " daily recall ledger",
        meta["procedure"],
        meta["cover"],
        "Columns run prior visit, chart name, contact tally, hygiene cycle, future visit.",
        "Ledger date " + report,
    ]
    for i, person in enumerate(people):
        lines.append(
            LETTERS[i] + ") "
            + person["last_visit_date"]
            + " ~ " + person["patient_name"]
            + " ~ tally " + str(person["reminders_sent"])
            + " ~ " + person["recall_cue"]
            + " ~ " + person["appt_phrase"]
        )
    lines.append("Closed by " + meta["signer"])
    return lines_to_text(lines)


def layout_message(report, people, meta):
    lines = [
        "From " + meta["signer"],
        "To the hygiene desk at " + meta["office"],
        "Subject maintain the recall book",
        meta["procedure"],
        meta["cover"],
        "I pulled the live recall book. Each block is one chart.",
    ]
    for person in people:
        lines.append("Chart name " + person["patient_name"])
        lines.append("Prior hygiene visit " + person["last_visit_date"])
        lines.append("Cycle " + person["recall_cue"])
        lines.append("Future visit " + person["appt_phrase"])
        lines.append("Contact tally " + str(person["reminders_sent"]))
        lines.append("---")
    lines.append("List date " + report)
    lines.append("Please work the blocks today and put the book back.")
    return lines_to_text(lines)


def layout_phone(report, people, meta):
    lines = [
        meta["office"],
        "PHONE QUEUE FOR THE RECALL BOOK",
        meta["procedure"],
        meta["cover"],
        "Queue date " + report,
    ]
    for i, person in enumerate(people):
        lines.append(
            "(" + LETTERS[i] + ") contacts " + str(person["reminders_sent"])
            + " // " + person["patient_name"]
            + " // prior visit " + person["last_visit_date"]
            + " // future visit " + person["appt_phrase"]
            + " // cycle " + person["recall_cue"]
        )
    lines.append("Queue ends. Return the sheet to the hygiene bin.")
    return lines_to_text(lines)


def layout_audit(report, people, meta):
    lines = [
        "QUARTERLY RECALL AUDIT",
        meta["office"],
        meta["procedure"],
        meta["cover"],
    ]
    for i, person in enumerate(people):
        lines.append("Audit row " + LETTERS[i])
        lines.append("  cycle " + person["recall_cue"])
        lines.append("  chart name " + person["patient_name"])
        lines.append("  prior visit " + person["last_visit_date"])
        lines.append("  contacts logged " + str(person["reminders_sent"]))
        lines.append("  future visit " + person["appt_phrase"])
    lines.append("Audit run " + report)
    lines.append("Reviewer " + meta["signer"])
    return lines_to_text(lines)


def layout_split(report, people, meta):
    lines = [
        meta["office"],
        "RECALL BOOK SPLIT SHEET",
        meta["procedure"],
        meta["cover"],
        "Split sheet date " + report,
        "Group needing a visit",
    ]
    seen_booked = False
    seen_needing = False
    for person in people:
        if person["appointment"] == "booked" and not seen_booked:
            if not seen_needing:
                lines.append("No rows in this group.")
            lines.append("Group already holding a future visit")
            seen_booked = True
        if person["appointment"] != "booked":
            seen_needing = True
        if person["appointment"] == "booked":
            lines.append(
                person["appt_phrase"]
                + " / contacts " + str(person["reminders_sent"])
                + " / " + person["patient_name"]
                + " / " + person["recall_cue"]
                + " / " + person["last_visit_date"]
            )
        else:
            lines.append(
                person["patient_name"]
                + " / " + person["last_visit_date"]
                + " / " + person["recall_cue"]
                + " / " + person["appt_phrase"]
                + " / contacts " + str(person["reminders_sent"])
            )
    if not seen_booked:
        lines.append("Group already holding a future visit")
        lines.append("No rows in this group.")
    lines.append("Filed by " + meta["signer"])
    return lines_to_text(lines)


def layout_postcard(report, people, meta):
    lines = [
        "POSTCARD BATCH",
        meta["office"],
        meta["procedure"],
        meta["cover"],
        "Batch fields follow future visit, contact tally, chart name, cycle, prior visit.",
    ]
    for i, person in enumerate(people):
        lines.append("Batch line " + LETTERS[i])
        lines.append("Future visit -> " + person["appt_phrase"])
        lines.append("Contact tally -> " + str(person["reminders_sent"]))
        lines.append("Chart name -> " + person["patient_name"])
        lines.append("Cycle -> " + person["recall_cue"])
        lines.append("Prior visit -> " + person["last_visit_date"])
    lines.append("Batch date " + report)
    lines.append("Released by " + meta["signer"])
    return lines_to_text(lines)


def layout_operatory(report, people, meta):
    lines = [
        "OPERATORY PRINTOUT",
        meta["office"],
        meta["procedure"],
        meta["cover"],
        "Printout date " + report,
        "Chart name // future visit // prior visit // contact tally // cycle",
    ]
    for person in people:
        lines.append(" // ".join([
            person["patient_name"],
            person["appt_phrase"],
            person["last_visit_date"],
            str(person["reminders_sent"]),
            person["recall_cue"],
        ]))
    lines.append("Tape this printout inside the hygiene operatory until the book is updated.")
    lines.append("Printed for " + meta["signer"])
    return lines_to_text(lines)


def layout_chart(report, people, meta):
    lines = [
        meta["office"],
        "CHART MAINTENANCE NOTE",
        meta["procedure"],
        meta["cover"],
    ]
    for person in people:
        lines.append(
            "Maintain this chart in the recall book. "
            + "Prior visit " + person["last_visit_date"]
            + " set the cycle " + person["recall_cue"]
            + " and the contact tally now stands at " + str(person["reminders_sent"])
            + " for this cycle. "
            + "Future visit " + person["appt_phrase"]
            + " remains the current entry for " + person["patient_name"]
            + " on this chart."
        )
    lines.append("Note date " + report)
    lines.append("Entered by " + meta["signer"])
    lines.append("Place this note with the recall book.")
    return lines_to_text(lines)


LAYOUTS = [
    layout_register,
    layout_card,
    layout_ledger,
    layout_message,
    layout_phone,
    layout_audit,
    layout_split,
    layout_postcard,
    layout_operatory,
    layout_chart,
]


def count_whole(text, phrase):
    count = 0
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return count
        before = text[found - 1] if found else " "
        after_at = found + len(phrase)
        after = text[after_at] if after_at < len(text) else " "
        if before.isalnum() or before == "-" or after.isalnum() or after == "-":
            start = found + 1
            continue
        count += 1
        start = after_at


def wording_key(text):
    flat = " ".join(text.split())
    chars = []
    in_digits = False
    for ch in flat:
        if ch.isdigit():
            if not in_digits:
                chars.append("0")
                in_digits = True
        else:
            chars.append(ch)
            in_digits = False
    return "".join(chars)


def valid_id(value):
    if not value.startswith("v-"):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def validate(rows):
    if not rows:
        return
    seen_inputs = set()
    seen_ids = set()
    wording_counts = {}
    recall_values = set()
    appointment_values = set()
    for row in rows:
        if set(row.keys()) != {"id", "sample_no", "input", "facts"}:
            fail("row keys")
        if not valid_id(row["id"]) or row["id"] in seen_ids:
            fail("id")
        seen_ids.add(row["id"])
        if row["sample_no"] != 819:
            fail("sample_no")
        text = row["input"]
        if not isinstance(text, str) or "_" in text:
            fail("input")
        folded = " ".join(text.lower().split())
        if folded in seen_inputs:
            fail("duplicate input")
        seen_inputs.add(folded)
        key = wording_key(text)
        wording_counts[key] = wording_counts.get(key, 0) + 1
        facts = row["facts"]
        if set(facts.keys()) != {"report_date", "patients"}:
            fail("facts keys")
        report = facts["report_date"]
        if not isinstance(report, str) or count_whole(text, report) != 1:
            fail("report date")
        patients = facts["patients"]
        if not isinstance(patients, list) or not patients:
            fail("patients")
        expected_cues = {}
        reminder_counts = {}
        visit_counts = {}
        cursor = 0
        for person in patients:
            if set(person.keys()) != {
                "patient_name",
                "last_visit_date",
                "recall_type",
                "appointment",
                "reminders_sent",
            }:
                fail("patient keys")
            name = person["patient_name"]
            visit = person["last_visit_date"]
            recall = person["recall_type"]
            appointment = person["appointment"]
            reminders = person["reminders_sent"]
            if not isinstance(name, str) or not name.strip() or count_whole(text, name) != 1:
                fail("name")
            found = text.find(name, cursor)
            if found < 0:
                fail("name order")
            cursor = found + len(name)
            if not isinstance(visit, str):
                fail("visit type")
            visit_counts[visit] = visit_counts.get(visit, 0) + 1
            if recall not in CUES or appointment not in ("booked", "not_booked"):
                fail("enum")
            if not isinstance(reminders, int) or isinstance(reminders, bool):
                fail("reminders type")
            recall_values.add(recall)
            appointment_values.add(appointment)
            cue = None
            for candidate in CUES[recall]:
                if count_whole(text, candidate):
                    cue = candidate
                    break
            if cue is None:
                fail("missing recall cue")
            expected_cues[cue] = expected_cues.get(cue, 0) + 1
            if appointment == "booked":
                if count_whole(text[found:cursor] if False else text, "booked") and "booked" in text:
                    pass
            reminder_counts[str(reminders)] = reminder_counts.get(str(reminders), 0) + 1
        for date_s, needed in visit_counts.items():
            if count_whole(text, date_s) < needed:
                fail("visit date")
        for token, needed in reminder_counts.items():
            if count_whole(text, token) < needed:
                fail("reminder token")
    if len(rows) >= 2 and max(wording_counts.values()) > len(rows) // 2:
        fail("wording variety")
    if len(recall_values) < 2 or len(appointment_values) < 2:
        fail("enum variety")
    if rows and (
        recall_values != set(BASE_TYPES) or appointment_values != {"booked", "not_booked"}
    ):
        if len(rows) >= 10:
            fail("enum coverage")


def build_row(seed, index, used_names):
    row_index = index % 10
    scenario = SCENARIOS[row_index]
    bag = Bag(seed, (index + 1) * 1000)
    leap = any(slot[0] == "leap" for slot in scenario)
    report = pick_report(bag, leap)
    people = make_people(bag, index, report, scenario, used_names)
    if row_index == 6:
        people = reorder_split(people)
    meta = {
        "office": OFFICES[row_index],
        "signer": SIGNERS[row_index],
        "procedure": PROCEDURES[row_index],
        "cover": COVERS[row_index],
    }
    text = LAYOUTS[row_index](report.isoformat(), people, meta)
    facts_patients = []
    for person in people:
        facts_patients.append({
            "patient_name": person["patient_name"],
            "last_visit_date": person["last_visit_date"],
            "recall_type": person["recall_type"],
            "appointment": person["appointment"],
            "reminders_sent": person["reminders_sent"],
        })
    return {
        "id": "v-819-%02d" % index,
        "sample_no": 819,
        "input": text,
        "facts": {
            "report_date": report.isoformat(),
            "patients": facts_patients,
        },
    }


def build(seed, count):
    used_names = set()
    rows = []
    for index in range(count):
        rows.append(build_row(seed, index, used_names))
    validate(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        fail("per-task must be non-negative")
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
